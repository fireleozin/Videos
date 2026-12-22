# API local do Destaq, antes Estúdio de Cortes (contrato entre o motor Python e a interface web)

Servidor: FastAPI em `http://localhost:8765`, servindo também a interface (arquivos de `web/dist`).
Todas as rotas JSON ficam sob `/api`. Textos em português. Tempos em segundos (float). Datas em epoch (s).

## Sistema e configuração
- `GET /api/sistema` → `{versao, simulacao: bool, credencial_ok: bool, encoder: "h264_amf"|"libx264"|...,
  armazenamento: [{nome: "C:", livre_gb, total_gb}], ocupado_gb_dados}`
- `GET /api/atividade` → `{trabalhos: [{tipo: "analise"|"renderizacao"|"previa"|"download"|"referencia",
  lote?: id, titulo, progresso: 0-1, mensagem, atual?: n, total?: n}], aguardando_revisao: n}`
  (o cabeçalho mostra "Renderizando 2 de 5 ▬ 64%"; a barra lateral mostra badges)
- `GET /api/config` → objeto de configuração (ver `cortes_app/config.py`), **sem** a chave; traz `tem_chave: bool`.
- `PUT /api/config` → recebe o objeto (campos parciais aceitos). `anthropic_api_key` só é gravada se vier não vazia;
  `"anthropic_api_key": "-"` apaga.
- `GET /api/regras` → `{texto}` ; `PUT /api/regras` `{texto}`

## Aparência (estilo visual dos vídeos)
- `GET /api/aparencia` → `{estilo: "padrao", titulo: {mostrar, fonte, cor, tamanho_pct, largura_max_pct,
  fundo: {mostrar, cor, opacidade_pct}, espacamento_pct, pos_x_pct, pos_y_pct}, legenda: {fonte, cor, cor_destaque,
  tamanho_pct, contorno, pos_y_pct, max_palavras}, identidade: {mostrar, nome, arroba, avatar_url|null},
  marca_dagua: {mostrar, texto}, memes: {emojis: bool, zoom: bool}}`
- `PUT /api/aparencia` → mesmo formato. `GET /api/aparencia/estilos` → `[{id, nome, cores: [hex, hex], aparencia}]`
  (Padrão, Neon, Minimal, Podcast, Gamer). `POST /api/aparencia/avatar` (multipart `arquivo`) → `{avatar_url}`.
- `GET /api/aparencia/previa.png?formato=vertical|horizontal&modo=...` → imagem 1080x1920 (ou 1920x1080) com o
  estilo aplicado sobre um quadro de exemplo (usada na prévia ao vivo).

## Lotes (um lote = vídeos de entrada → sugestões → vídeos prontos)
- `GET /api/lotes` → `[{id, nome, criado, modo: "cortes"|"edicao", formato, etapa, progresso, mensagem,
  n_sugestoes, n_aprovados, n_prontos, miniatura_url|null}]` (mais recentes primeiro)
  - etapas: `na_fila, baixando, transcrevendo, escolhendo, criticando, previas, revisao, renderizando, pronto, erro`
- `POST /api/upload` (multipart `arquivo`, envio em streaming) → `{caminho, nome, tamanho}`
- `POST /api/lotes` `{modo, formato, nome?, links: [], caminhos: [], referencias: [ids]|null,
  opcoes: {quantidade?, duracao_alvo_s?, qualidade?: "1080p"|"720p", avaliador?: "claude"|"heuristica",
  whisper?: "large-v3-turbo"|"small"}}` → `{id}` (inicia a análise em segundo plano)
- `GET /api/lotes/{id}` → `{id, nome, criado, modo, formato, etapa, progresso, mensagem, erro, log_final,
  videos: [{id: "V1", nome, duracao, vertical, url, miniatura_url}], plano: <ver abaixo>|null,
  prontos: [{item_id, arquivo, url, duracao, titulo, horario, descricao, hashtags, legenda_completa,
  qualidade: {tecnico: [str], visual: {nota, aprovado, problemas: [str]}}, postado: bool}]}`
- `PUT /api/lotes/{id}/plano` → grava o plano editado (só fora de etapas em andamento; senão 409).
- `POST /api/lotes/{id}/renderizar` `{itens?: [ids]}` → 202. `POST /api/lotes/{id}/reanalisar` → 202.
- `POST /api/lotes/{id}/previa/{item_id}` → 202 (gera em segundo plano; acompanhar por `previa_estado` no plano)
- `DELETE /api/lotes/{id}` → apaga o lote (não apaga vídeos do PC usados por caminho).
- `GET /api/lotes/{id}/linha_do_tempo/{video_id}?barras=400` → `{duracao, barras: [0..1], reacoes: [[ini, fim]],
  fala: [[ini, fim]]}` (intensidade do áudio para desenhar a linha do tempo)
- `GET /api/lotes/{id}/transcricao/{video_id}` → `{segmentos: [{ini, fim, texto}]}`

### Plano (modo cortes)
`{modo: "cortes", cortes: [Corte]}` com
`Corte = {id: "C1", aprovado, titulo_gancho, ganchos_alternativos: [str], descricao, motivo, forca: 0-100,
nota_gancho, nota_arco, nota_emocao, nota_autonomia, longo: bool, horario: "18:00", modo: "auto"|"rosto"|"duplo"|
"cinema", desfocar: bool, tirar_pausas: bool, formato: "vertical", trechos: [{video, inicio, fim}],
duracao: s_bruto, duracao_estimada: s_depois_das_pausas, etiquetas: ["Risadas · pico de áudio", ...],
critica: {veredito: "aprovar"|"ajustar"|"rejeitar", nota, problemas: [str]}|null,
previa_url|null, previa_estado: "pronta"|"gerando"|"erro"|null, emojis: [{t, emoji}]?}`

#### Campos novos da 1.4.0 (`plano.versao: 2`)
Plano sem `versao` (= 1, lotes antigos) não tem nenhum destes campos e funciona igual: quem lê usa o padrão
indicado. Todos os tempos (`inicio`, `fim`) são do **vídeo original** (`video` = "V3"...), como nos `trechos`.

- `plano.sugestoes: [Corte]` — "Outras sugestões" (até 15 no total com os `cortes`), em ordem, mesmo formato do
  corte, com `id: "S1"...`, `aprovado: false`, `reserva: false`, `sugestao: true`, `horario: ""` e sem prévia.
  `forca` é a nota e `motivo` a linha de explicação. Para usar uma, a tela copia para `cortes` com id novo.
  Padrão: `[]`.
- `plano.horas_camera: {confiavel, ajuste_min, n_horas_faladas}` — conferência do relógio da câmera com as
  horas ditas na fala ("agora são 8h44"). Padrão: ausente.
- `Corte.ocultar: [{video, inicio, fim, motivo, acao, texto, prob?}]` — o que o render tem de esconder. Lista
  também para a revisão mostrar ("o que foi escondido"). Padrão: `[]`.
  - `acao: "bipar"` — áudio bipado/silenciado em [inicio, fim] (já inclui ±0,25 s de margem) e `•••` na
    legenda. `motivo`: `endereço`, `telefone`, `cpf`, `placa`, `cep`, `nome` (nome de terceiro dito na fala).
  - `acao: "mascarar"` — áudio normal, a palavra vira `•••` na legenda (nunca some calada). `motivo:
    "baixa_confianca"`: probabilidade do Whisper < 0,25, palavra com 4+ letras e fora da lista de palavras comuns
    (tá, né, mano, isso, como, para...); no máximo 1 `•••` por bloco de legenda (`prob` vem junto).
  - `acao: "sem_legenda"` — áudio normal, a palavra NUNCA aparece na legenda. `motivo`: `gps` (voz do GPS/app
    por baixo da fala), `oracao`, `cortesia`.
- `Corte.abrir_com: {video, inicio, fim, texto, t_no_corte, motivo}|null` e `Corte.abrir_com_ligado: bool` —
  sugestão de cold open: 1,2 a 3,5 s da frase mais forte (que aparece depois dos 5 s), frase completa, sem o
  desfecho. **Desligado por padrão** (`abrir_com_ligado: false`); o render só usa com `true`. Padrão: `null`.
- `Corte.selos: [{t, trecho, video, inicio, texto, papel}]` e `Corte.selos_ligado: bool` — só no arco do dia
  (`arco_do_dia: true`): selo de horário no começo do trecho de índice `trecho` (`t` = início desse trecho na soma
  BRUTA dos trechos, antes de tirar as pausas: o render deve converter pelo índice). `texto` ex.: "06:17 · META",
  "20:44 · RESULTADO R$ 1.008"; `papel`: `setup` (meta/plano)|`virada`|`cansaco`|`meio` (desabafo/expectativa)|`payoff` (revelação; o selo
  diz só "RESULTADO", sem o valor, para não entregar antes da fala)|`fecho` (só a hora)|`parte1`/`parte2`. `selos_ligado: false` quando a hora da câmera
  não foi confirmada pela fala (vem `aviso_selos` com o motivo). Padrão: `[]` / `false`.
- `Corte.podas: [{video, inicio, fim, motivo: "retake"|"repeticao"|"gagueira"|"muleta"|"promessa", texto}]` e `Corte.trechos_antes_da_poda:
  [Trecho]` — o que a poda automática tirou de dentro do corte (os `trechos` já vêm divididos). "Desfazer poda" =
  voltar `trechos` para `trechos_antes_da_poda`. Padrão: ausentes.
- `Corte.sugerido_por: "claude"|"heuristica"`, `Corte.sugestao_original: {titulo_gancho, forca, trechos,
  aprovado, reserva}` (como saiu da análise; escrito só pelo motor), `Corte.tipo_historia: str`.
- Modo Claude: `Corte.fala_chave: str` (citação literal pedida ao Claude) e `fala_chave_ok: true|false|
  "aproximada"|"fora_do_trecho"|null` (compara sem acento e com pra/para, tá/está... iguais; 0,6-0,8 = "aproximada",
  só aviso); fala que não existe em nenhum vídeo → `aprovado: false` e `descartado_por: "fala_chave_inexistente"`.
  `avisos: [str]` traz o motivo para a revisão.
- `Corte.selos[].tempo` = `inicio` (tempo do vídeo de origem): o render usa `{video, tempo}` e converte pelo corte
  das pausas. Arco do dia por papéis (`arco_papeis: true`, `papeis: [...]`): setup (meta) → virada → cansaco → meio
  (desabafo/expectativa) → payoff (revelação curta) → fecho; o selo do fecho mostra só a hora.
- `Corte.parte: {n, de, grupo}` (as duas partes têm o mesmo `grupo`; a reserva nunca separa o par e o agendamento
  põe a Parte 1 antes da 2). `Corte.pergunta_resultado: true` = a pergunta do resultado ("chuta quanto eu
  faturei"), agendada antes da revelação do dia. O render põe o selo "PARTE 1" / "PARTE 2" (mesma pílula de 46 px do
  selo de horário) de 0,2 a 2,7 s, logo abaixo do gancho e fora dos olhos. Sem tela final (continua desligada).
- Série do canal congelada por lote (`lote.json`): `data_gravacao: "AAAA-MM-DD"` (o `dia` do lote, ou a data da 1ª
  imagem dos vídeos, ou o dia em que o lote foi criado) e `selo_serie: {texto, data, fixado_em}` — o texto do selo
  ("DIA 12 · META 30K: R$ 8.400") calculado pelo DIA DA GRAVAÇÃO (N contado do `comeco`; acumulado = o de antes dos
  dias anotados + os `dias{}` até essa data) e gravado no 1º render final; renders seguintes (depois da meia-noite,
  com o acumulado maior, "gerar de novo") usam o mesmo texto. Para trocar: a tela edita `selo_serie.texto` ou apaga
  `selo_serie` (recalcula no próximo render). Série desligada no canal = sem selo, mesmo congelado. Só congela
  quando o faturamento do dia gravado já está anotado (ou a série não conta dias).
- `lote.serie_faturamento_pendente: {data, canal, pergunta}|null` — série ligada e o dia gravado sem valor em `dias`:
  a revisão pergunta `pergunta` ("Quanto o Danilo fez em 13/12?") e grava com `POST /api/canais/{canal}/faturamento
  {valor, data}`. Atualizado no fim da análise e no começo do render (null quando não falta nada).
- `Corte.relatorio_render.avisos: [str]` (e `aviso_previa`): ex. "A prévia sai sem o desfoque; o vídeo final sai com
  desfoque" (prévia de corte com `desfocar`), e o motivo de cada refazer ("refeito sem o meme"); `refeito: [str]`.
- Hashtags por canal: `config.canais[i].hashtags` (texto). Enquanto nenhum canal tem o campo, a lista antiga global
  `config.hashtags` vale só para o `canal_padrao`; os outros canais ficam sem hashtags fixas. Tema por canal:
  `config.temas[canal]` = "motorista" | "generico" | "auto" (canal sem tema = genérico; "auto" só liga com palavras
  exclusivas do tema). `numeros.UNIDADES_NAO_DINHEIRO` e `numeros.eh_dinheiro(palavras, i0, i1)` são a fonte
  única do "é dinheiro?" (legenda e pop-up).
- Dois cortes escolhidos que contam a mesma história (vídeos seguidos, ou previsão → "olha o que eu falei"): "Parte 1/2".
  Etiqueta "História em 2 partes" = os dois vídeos já foram juntados num longo.
- `Corte.exige_consentimento: true` — fala da vida privada de outra pessoa (salário, aposentadoria, aluguel...):
  nunca entra sozinho nos cortes, só em `sugestoes`, com o motivo explicado.
- `Corte.avisos` também traz "Começa sem ninguém na câmera…" quando os primeiros 3 s não têm rosto.
- Números por extenso: `cortes_app/numeros.py` (`converter_palavras(palavras)` → `[(i0, i1, "R$ 1.008,69")]` para a
  legenda trocar as palavras i0..i1; `numeros_no_texto`). O pop-up de dinheiro (`efeitos.achar_dinheiro`) já usa.
- `ocultar` com `motivo: "palavra_duvidosa"` / `acao: "sem_legenda"`: palavra que o Whisper ouviu sem certeza
  (`legendas.palavra_duvidosa`), decidida na seleção para aparecer na revisão e poder ser liberada. Nunca é duvidosa:
  hotword e "jeito de falar" do canal, palavra que a pessoa repete no lote e palavrão. No plano 2 o render só obedece
  a lista; no plano antigo ele ainda decide sozinho, mas respeita `ocultar_liberado`.
- Nomes: `config.canais[i].nomes_liberados: [str]` nunca são bipados. 1.7.4: canal novo (`POST /api/canais`) nasce com
  uma cópia dos do canal padrão, e a tela ("Adicionar nome", em Nomes liberados) usa o mesmo POST que a revisão ("Liberar
  sempre"): nome de pessoa de 2 a 40 letras, repetido não duplica, resposta `{nomes}`. `GET/POST /api/canais/{canal}/nomes_liberados`
  (`{nome}`) e `DELETE ...?nome=`; 400 se o nome não for de pessoa, 404 canal inexistente. Opção do lote
  `opcoes.cenas_encenadas: true` (novelinhas com conhecidos): nome dito não é bipado; endereço, telefone, CPF, placa e
  CEP continuam sempre bipados.
- Partes: o agendamento põe "PARTE 1 · A PARTE 2 SAI ÀS 21H · " / "PARTE 2 · A PARTE 1 ESTÁ NO PERFIL · " no começo da
  `descricao` (sem duplicar) e, se uma parte ficar fora dos vídeos para postar ou a 2 for antes da 1, um aviso em
  `Corte.avisos` (refeito na edição da tela).
- Hashtags padrão do canal original: `#motoristadeaplicativo #uber #metafinanceira #rotinademotorista` (a lista
  padrão antiga, se nunca foi editada, vira a nova; lista editada nunca é trocada). Com a lista padrão, hashtag de
  plataforma (#99pop, #uber…) só fica se a plataforma foi dita no lote.
- `Corte.avisos` também traz "Rebaixado para a reserva: …" (o acabamento deixaria o curto abaixo de 14 s líquidos) e o
  aviso de lista de privacidade não refeita (edição sem a transcrição de um vídeo, plano 2).
- `Corte.ajustes_inicio: [str]` — como o começo foi ajustado ("puxado para a frase-gancho", "sem o vocativo
  solto", "começa com rosto na câmera").

Registro de decisões (gabarito): `dados/decisoes.jsonl`, um JSON por linha, gravado ao salvar a revisão
(`PUT .../plano`), ao gerar e ao marcar postado/descartado: `{lote, corte, evento: "revisao"|"gerar"|"postado",
sugerido_por, nota, nota_revisor, longo, tipo_historia, estado: "aprovado"|"reserva"|"descartado"|"postado"|
"sugestao", estado_sugerido, gancho_de, gancho_para, gancho_editado, trechos_editados, trechos_de, trechos_para,
postado, quando}`. Passou de 5 MB vira `decisoes.1.jsonl`. Falha ao registrar nunca bloqueia a ação. Para ler, use
`pipeline.ler_decisoes()` (pula linha cortada por queda de energia). Cada vídeo em `lote.json` guarda
`transcricao_chave` (a transcrição que o lote usou; nunca muda, nem se as hotwords do canal mudarem).

### Plano (modo edição)
`{modo: "edicao", edicao: {id: "E1", titulos: [str], titulo, descricao, formato, legendas, tirar_pausas, desfocar,
modo, trechos: [{video, inicio, fim, capitulo}], duracao, duracao_estimada, previa_url, previa_estado,
momento_thumbnail: {video, inicio, fim}}}`
1.4.1 (só quando o tipo não é "conversa"): `tipo_video`, `trechos_fala` (o roteiro só de fala, para voltar),
`narracao: true` e `duracao_narracao` (tipos com narração; aí `tirar_pausas` é false e os trechos são os pedaços da
linha do tempo da narração), e trechos com `sem_fala: true` (cenas sem fala do vlog/B-roll).

## Mídia
- `GET /midia/{caminho_relativo_a_dados}` e `GET /api/video?lote=..&video=V1` → vídeo com suporte a `Range`
  (para o player rodar sem carregar o arquivo inteiro). Miniaturas JPG em `/api/miniatura?lote=..&video=V1&t=12.5`.

## Biblioteca (Meus cortes) e Publicar
- `GET /api/cortes?busca=&filtro=todos|cortes|edicao&ordem=recentes|nota` → todos os vídeos prontos de todos os lotes:
  `[{lote, item_id, titulo, url, miniatura_url, duracao, formato, criado, horario, postado, descricao, hashtags,
  legenda_completa, nota_visual}]`
- `PUT /api/cortes/{lote}/{item_id}` `{postado?, descricao?, hashtags?, titulo?}`

## Baixar mídia
- `POST /api/downloads` `{url, qualidade: "1080p"|"720p"|"melhor", depois: "nada"|"criar_lote", modo?}` → `{id}`
- `GET /api/downloads` → `[{id, url, plataforma: "youtube"|"tiktok"|"instagram"|"twitch"|"kick"|"drive"|"outro",
  titulo, progresso, velocidade, eta, estado: "na_fila"|"baixando"|"pronto"|"erro", erro, arquivo, duracao,
  miniatura_url, criado}]`
- `DELETE /api/downloads/{id}`
- 1.4.1: link de **um arquivo** do Google Drive (`drive.google.com/file/d/<id>/view`, `open?id=`, `uc?id=`) baixa
  direto de `drive.usercontent.google.com/download?id=<id>&export=download&confirm=t`, com o nome original do
  `Content-Disposition` (limpo: sem pastas, sem caracteres/nomes proibidos do Windows, até 120 letras). Só vídeo
  (MP4, MOV, MKV, WEBM, M4V, AVI, 3GP) e áudio (M4A, MP3, WAV, AAC, OGG, OPUS, FLAC, WMA); até 30 GB (vídeo) / 2 GB
  (áudio), espaço livre conferido; baixa para `.parcial`, confere a assinatura do formato e o ffprobe, e só então
  troca o nome (senão apaga). Download de áudio sai com `audio: true` e sem miniatura (nunca cria lote sozinho).

## Referências de estilo
- `GET /api/referencias` → `[{id, nome, links, ativa, guia, resumo, videos: [...], status: {etapa, mensagem, erro}}]`
- `POST /api/referencias` `{nome, links}` → `{id}` (inicia a análise); `PUT /api/referencias/{id}` `{guia?, ativa?}`;
  `POST /api/referencias/{id}/analisar`; `DELETE /api/referencias/{id}`

## Previsão do tempo (tela Hoje; Open-Meteo, só uso não comercial)
- `GET /api/clima` → `{cidade: {nome, admin1}|null, timezone, utc_offset, atualizado_em|null, desatualizado,
  atual: {temperatura, codigo, descricao, icone, mm, de_dia}|null, horas: [{data, dia: "hoje"|"amanha", hora,
  temperatura, chance, mm, codigo, icone}], dias: [{data, dia_semana, max, min, chance, mm, codigo, icone, descricao}]}`.
  Cidade de `config.cidade_clima` (sem padrão). Cache em `dados/clima.json` (30 min); sem internet devolve o cache com
  `desatualizado: true`; sem cache, **503** `{detail}` (a interface mostra a mensagem, não "app fechado").
- `GET /api/clima/cidades?q=` → até 8 `{nome, admin1, latitude, longitude, timezone, pais, pais_codigo}`, Brasil
  primeiro. Sem internet: 503 `{detail}`.

## Interface da 1.4.0 (rotas novas)
- `GET /api/aparencia/opcoes` → `{estilos_legenda: [id], estilos_gancho: [id], gancho_padrao_canal: {canal: id}}` (de
  `config.ESTILOS_LEGENDA`/`ESTILOS_GANCHO`): a tela monta as escolhas a partir daqui e dá nome em português a cada id
  (id que ela não conhece aparece com o nome arrumado). `aparencia.titulo.estilo` (""= o do canal) e
  `aparencia.titulo.rotulo_noticia`; `aparencia.memes.auto`, `.comentarios_auto` e `.abertura_forte` são os padrões
  do lote (desligados).
- Série do canal (`canais[i].selo_serie` = `{ligado, tipo: "dia"|"episodio"|"livre", texto, n, acumulado, valor_total,
  comeco: "AAAA-MM-DD", dias: {"AAAA-MM-DD": valor}}`; marcadores do texto: `{n}`, `{total_curto}`, `{acumulado}`,
  `{pct}`, `{total}`, `{falta}`):
  `GET /api/canais/{canal}/serie`; `PUT /api/canais/{canal}/serie` (campos parciais; no tipo "dia" o `n` é contado do
  `comeco`, dia 1 = começo); `POST /api/canais/{canal}/faturamento {valor, data?}` ("Quanto você fez hoje?": gravar de
  novo no mesmo dia corrige, o acumulado soma só a diferença). `PUT /api/config` ignora `canais` (rotas próprias).
- Revisão: `Corte.ocultar_liberado: [{video, inicio, acao, texto?}]` ("Tirar bipe", "Mostrar") é gravado pela tela; ao
  salvar o plano o servidor tira de `ocultar` os itens liberados, mesmo que o motor os encontre de novo. Corte trazido
  de `sugestoes` vem com id novo e `veio_de: "S3"` (leva o registro do motor junto). A tela liga a abertura forte com
  `abrir_com_ligado` e `cold_open` iguais. `relatorio_render` e `efeitos_usados` são só do motor.

## Música e ritmo (1.5.0)
Rotas em `cortes_app/musica_api.py`; lógica em `musica_yt.py` (busca/download/biblioteca/escolha no render) e
`ritmo.py` (BPM e batidas, só numpy). Arquivos em `dados/musicas/` (no D:, fora do git): `youtube/` (baixadas pelo
app, índice em `biblioteca.json`), `livres/` (o que a usuária puser: Biblioteca de Áudio do YouTube, Pixabay Music),
`audios/` (MP3 extraídos) e `avisos.json` (aviso de risco aceito por canal). Cache das batidas em `dados/cache/ritmo/`
(chave = caminho + tamanho + data do arquivo) e trechos de 20 s em `dados/cache/musica_previa/` (guarda os 40 últimos).
- `GET /api/musica?canal=` → `{faixas: [Faixa], aviso_aceito, canal, baixando: n, fontes_livres: [{id, nome, url,
  descricao, passos: [str]}], pastas: {livres, youtube, audios}, config: {musica_cortes, musica_edicao,
  musica_arquivo, musica_pasta, musica_lu_abaixo_voz}}`. Canal inexistente: 404.
  `Faixa = {id: "yt_<id do vídeo>"|"lv_<sha1>", origem: "youtube"|"livre", titulo, autor, url_origem, duracao,
  arquivo_url|null, nome_arquivo, tamanho, bpm|null, confianca: 0-1|null, estado: "pronto"|"baixando"|"analisando"|
  "erro", progresso: 0-1|null, erro, criado, risco: bool (true = do YouTube), miniatura_url|null}` (sem o caminho do
  PC). Faixa livre sem BPM entra para análise em segundo plano; a tela repete o GET enquanto houver "analisando".
  `confianca < 0,3` = "sem batida clara" (o "Cortar no ritmo" não mexe em nada com < 0,15).
- `POST /api/musica/aviso {canal}` → `{ok, canal}`: "Entendi" do aviso de risco de strike (uma vez por canal).
- `GET /api/musica/buscar?q=` → `{resultados: [{video_id, titulo, autor, duracao, url, miniatura_url, baixada,
  longa (> 20 min), ao_vivo}]}` (yt-dlp `ytsearch10`, `--flat-playlist`, nada é baixado). `q` com menos de 2 letras:
  400; sem internet/YouTube recusou: 502 com a mensagem.
- `POST /api/musica/previa {video_id, duracao?}` → `{url, segundos: 20}` (baixa ~20 s só do áudio, a partir de
  min(30 s, 1/4 da música); demora uns segundos). `GET /api/musica/previa/{arquivo}` toca o trecho (aceita Range).
- `POST /api/musica/baixar {video_id, titulo?, autor?, duracao?, canal}` → `{id}`; **409** se o aviso do canal ainda
  não foi aceito; 400 se passar de 20 min. Baixa só o áudio (`ba[ext=m4a]/ba`, até 80 MB) em segundo plano para uma
  pasta temporária, confere o tipo REAL pelo ffprobe (só áudio, formato e codec conhecidos, 5 s a 20 min; capa de
  álbum aceita; arquivo com vídeo é recusado e nada fica guardado), move para `youtube/<id>.<ext>` e mede o BPM.
  Login/verificação do YouTube: tenta com o navegador de Configurações › Downloads, como o resto do app.
- `GET /api/musica/arquivo/{id}` → o áudio (Range). `DELETE /api/musica/{id}` apaga o arquivo (e a linha do índice);
  409 se ainda baixando; arquivo preso no Windows: 409 com a mensagem.
- `POST /api/musica/abrir_pasta {qual: "livres"|"youtube"|"audios"}` → abre no Explorador.
- `POST /api/musica/extrair_audio {lote, item_id}` (vídeo pronto, arquivo dentro de `prontos/`) ou `{lote, video:
  "V1"}` (original) → `{nome, caminho, tamanho, url}`: MP3 192 kbps em `dados/musicas/audios/` (nunca na pasta
  Downloads do Windows, que fica no C:). `GET /api/musica/audio/{nome}.mp3` baixa o arquivo.
- Separar a voz do rádio do carro (Demucs): **depois** (PyTorch ~2 GB e minutos por vídeo na CPU; seria instalado
  sob demanda na pasta do app no D:).

Escolha da música no plano (gravada pela revisão com o `PUT .../plano` de sempre; ausente = como antes):
- `plano.musica = {modo: "config"|"nenhuma"|"faixa", faixa?: id, ritmo?: bool, volume?: "baixo"|"medio"|"alto"}`
  ("config" = Configurações › Edição: `musica_cortes`/`musica_edicao` + arquivo ou pasta). Vale para cortes e edição.
  1.6.1 (M1): `ajuste?: número` = ajuste fino em % por cima do nível (-50 a +100; 0 = sem ajuste; "+30%" ≈ +2,3 dB),
  vira `musica_ajuste_pct` na configuração resolvida. A mesma escolha vale para a **narração por cima**: o render da
  narração mistura a música uma vez só sobre o áudio final (loop até o fim, abaixando sob a narração e a fala da câmera,
  fade de 1,5 s no fim; nunca por pedaço) e anota `relatorio_render.musica` (nome do arquivo).
- `Corte.musica` / `plano.edicao.musica = {modo: "lote"|"nenhuma"|"faixa", faixa?: id}` ("lote" = a do lote).
- O render recebe a configuração já resolvida por `musica_yt.cfg_do_corte(cfg, corte, plano)` (pipeline, render e
  prévia): `musica_cortes/musica_edicao`, `musica_arquivo`, `musica_pasta`, `musica_ritmo` e `musica_lu_abaixo_voz`
  (baixo 22, médio 18, alto 14 LU abaixo da voz). Faixa apagada: sai sem música (`musica_faltando`).
- "Cortar no ritmo" (`musica_ritmo`, desligado por padrão): com música e batida clara, a troca de cena entre trechos
  (não entre planos do mesmo trecho) vai para a batida mais perto (±120 ms) mexendo só no silêncio do fim da cena
  (nunca antes de 0,08 s depois da última palavra; alonga no máximo até 0,06 s antes da próxima palavra do original);
  pop-ups e zoom/punch-in também vão para a batida (±120 ms). A música começa no 0 do vídeo e repete (as batidas
  repetem junto). `efeitos_usados.ritmo: bool` diz se foi usado.

## Narração e tipo do vídeo (1.4.1)
Edição completa com dois jeitos de ter o áudio: **do próprio vídeo** (`conversa`, o de sempre; `vlog`, falas + cenas
curtas sem fala) ou **narração por cima** (`montado`, `bruto`, `hibrido`). A narração é a linha do tempo mestre.
- `POST /api/lotes` aceita em `opcoes`: `tipo_video: "conversa"|"vlog"|"montado"|"bruto"|"hibrido"`,
  `narracao: "<caminho do áudio>"` (obrigatório e conferido nos 3 tipos com narração: existe, é áudio ou vídeo com
  som; senão 400) e `sugestao_tipo: {tipo, motivo}` (a sugestão que a tela mostrou). Sem `tipo_video` (ou
  "conversa" sem narração) o lote é exatamente o da 1.4.0 (nada novo é gravado).
- `POST /api/narracao/sugerir` `{caminhos: [str], narracao?: str}` → `{tipo, nome, motivo, duracao_videos,
  duracao_narracao}`. Pela duração dos arquivos e, se já houver, a transcrição em cache (nada é transcrito aqui).
- `POST /api/narracao/escolher_arquivo` → `{caminho, nome, duracao}` (janela do Windows; `caminho: ""` se cancelar).
- `GET /api/narracao/arquivo?caminho=` → `{caminho, nome, duracao}` ou 400 (caminho colado).
- `GET /api/narracao/audios_baixados` → `[{caminho, nome, duracao, criado}]` (áudios do Baixar mídia).
- `GET /api/lotes/{id}/narracao` → `{ativo, edicao, tipo, nome_tipo, nomes, sugestao, tem_narracao, arquivo_nome,
  desloc, volume_original_db, abafar, legenda_narracao, esticar, estender, bipe_palavrao, encurtar_silencios,
  abaixar_fala_antiga, placas, candidatos_visuais: [{id, n, palavra, fala, v_estimado,
  opcoes: [{v, video, v_local, rel}]}], limites: {volume_min: -24, volume_max: 0,
  desloc_max: 30, ajuste_max: 15, vel_min: 0.85, vel_max: 1.25}, duracao_narracao, duracao_video,
  ancoras: [{id, n, v, ajuste, ativa, auto, nota, fala, cena, video, v_local, erro}],
  resumo: {duracao, vel_min, vel_max, segmentos, avisos: [str], sem_fala_s, fala_camera_s, narracao_s}}`.
  `n` = tempo na narração, `v` = tempo na linha do tempo dos vídeos (um depois do outro), `ajuste` = empurrão da
  cena (s), `erro` = quanto a cena ficou fora do lugar depois do limite de velocidade.
- `PUT /api/lotes/{id}/narracao` `{tipo?, desloc?, volume_original_db?, abafar?, legenda_narracao?, esticar?,
  estender?, bipe_palavrao?, encurtar_silencios?, abaixar_fala_antiga?, placas?, ancoras?: [{id, ajuste?, ativa?}],
  nova_ancora?: {n, v}, apagar_ancora?: id, dispensar_visual?: n}` → o mesmo do GET.
  Refaz o plano só com o cache (nunca transcreve de novo) e atualiza `plano.json` (trechos, duração). Valores fora
  do limite são presos no limite (volume nunca abaixo de -24 dB: o som original nunca zera). 409 com o lote em
  andamento; 400 para tipo com narração num lote criado sem narração.
- Render: os tipos com narração têm render próprio (`narracao.renderizar`): cada pedaço (com a sua velocidade, já
  com as legendas) é gravado num arquivo, um de cada vez (memória baixa), com o encoder final; junta sem regravar e
  só mistura o som: narração (passa-alta, compressor) na frente, som original com o volume escolhido e abafado por
  sidechain enquanto a narração fala; -14 LUFS / -1,5 dBTP. Legenda da narração no estilo `branca` (Montserrat
  ExtraBold ~74 px, branca, contorno 1,6, sombra suave, a ~70% da altura, sem tarja; palavrão com * só na legenda);
  no `hibrido` a fala da câmera mantém o estilo do canal e o volume cheio. Estado em `<lote>/narracao.json`.
- Estilo de legenda novo `branca` ("Só letra branca") também na Aparência (`/api/aparencia/opcoes`).
- Ajustes de 15/12 (depois do vlog do dia 14), todos ligados por padrão e com chave na revisão:
  - legenda `branca` maior e em CAIXA ALTA (Montserrat ExtraBold 92, contorno 2,4, sombra 3, MarginV 540), até 3
    palavras / ~17 letras por bloco; cada palavra só aparece quando é dita (as próximas ficam invisíveis com
    `{\alpha&HFF&}` e guardam o lugar);
  - a narração é transcrita com um `initial_prompt` de gíria (tá, tô, pra, cê, nóis, tamo, vamo que vamo…) + o "jeito
    de falar" e os nomes do canal; a legenda nunca "corrige" a gíria. Cache próprio (`narr_<chave>_g<prompt>.json`);
  - `bipe_palavrao`: a voz some no palavrão e entra o bipe de 1 kHz do app; a legenda mostra C*RALHO (lista da
    seleção `heuristica.PALAVRAO`, a censura padrão e gírias como "carai"; a troca do "jeito de falar" não conta);
  - `encurtar_silencios`: silêncio de mais de 3 s na narração vira ~1 s (âncoras e legendas remapeadas);
  - `abaixar_fala_antiga` (montado/bruto): onde o vídeo já tem fala (transcrição do vídeo), o som original vai a
    -30 dB; o resto do ambiente fica no volume escolhido;
  - velocidade por trecho: 0,85-1,25x onde há fala na câmera ou rosto (cache da análise); 0,65-1,6x no resto (tela do
    celular, estrada);
  - `candidatos_visuais`: falas que citam algo visível (99, calculadora, Mercedes, carregador…) sem âncora perto; a
    revisão mostra 7 quadros em volta de onde a fala cai hoje e um clique vira `nova_ancora`;
  - `placas` (Estúdio: `opcoes.desfocar_placas`, sugerido ligado em vlog e narração): detector do app
    (`placas.py`, OpenCV, sem modelo), sem falsos de tela de celular (proporção 1,7-6,5; até 45% da largura e 12% da
    altura). No vlog liga `placas_auto` do corte (render normal). **A avaliar:** um YOLO de placas em ONNX
    (morsetechlab yolov11 license-plate) acertou bem mais no teste manual, mas é AGPL: não vem com o app.

## Efeitos prontos, animações do app e logo (1.5.0)
Lógica em `cortes_app/efeitos_prontos.py` (biblioteca e packs), `seguranca_midia.py` (conferência), `animacoes.py`
(ASS) e `extras_corte.py` (render); rotas em `efeitos_prontos_api.py`. Os arquivos ficam em `dados/efeitos_prontos/`
(no D:), nunca no repositório.

- `GET /api/efeitos_prontos` → `{itens: [EfeitoPronto], fila: {ativa, atual, pendentes, total, feitos, erros}, pasta,
  categorias: ["sons","overlays","transicoes","elementos"], hosts: [str], packs: [{id, nome, importado_em, n, recusados,
  licenca_texto}], defender: bool}` com `EfeitoPronto = {id, nome, categoria, fonte, fonte_nome, proprio, pack, url_pagina,
  host, licenca, licenca_url, atribuicao_obrigatoria, credito, autor, etiquetas, duracao, resolucao, orientacao, fundo,
  tem_audio, modo: "som"|"screen"|"screen_rapido"|"multiply"|"lumakey"|"colorkey"|"colorkey_preto"|"colorkey_duplo"|
  "sobrepor_inteiro"|"alfa"|"cartao", dica, tamanho_bytes, status: "a_conferir"|"aprovado"|"fora", baixado,
  baixando: "fila"|"baixando"|null, erro, arquivo_url, seguranca: {sha256, tamanho, tipo_real, antivirus, conferido_em,
  hash_da_lista, host}|null}`. Itens da lista curada (`efeitos_prontos/lista.json`) começam `a_conferir`; pack entra
  `aprovado`. Vídeo da lista baixa a versão leve (720p) quando existe.
- `POST /api/efeitos_prontos/baixar` `{ids: [..], refazer?}` | `{categoria}` | `{todos: true}` → `{na_fila, fila}` (um
  download por vez, em segundo plano). Falha vira `erro` no item (reprovado: "Recusado pela conferência de segurança: …").
  `POST /api/efeitos_prontos/parar` → `{tirados, fila}`.
- `PUT /api/efeitos_prontos/{id}` `{status?, nome?, categoria?, credito?}` (nome/categoria/crédito só nos itens de pack) →
  `EfeitoPronto`. `DELETE /api/efeitos_prontos/{id}` → `{item}` (pack: apaga tudo, `item: null`; lista: só o arquivo).
- `GET /api/efeitos_prontos/{id}/arquivo` → o arquivo (com `X-Content-Type-Options: nosniff`).
- `POST /api/efeitos_prontos/importar` (multipart `arquivo` = .zip, `nome?`; até 2 GB) e
  `POST /api/efeitos_prontos/importar_pasta` `{caminho}` → `{...biblioteca, relatorio: {pack, importados: [{arquivo, id}],
  recusados: [{arquivo, motivo}], repetidos, ignorados, licenca_texto}}`. Zip com caminho perigoso (`../`, `C:\`, UNC),
  link simbólico, bomba de zip, mais de 500 arquivos ou mais de 2 GB descompactado: **400 e nada é gravado**. Executável,
  script e compactado dentro do pack: recusados um a um (o resto entra). `POST /api/escolher_pasta?para=pack` abre a
  janela de pasta com o título do pack.
- Conferência de TODO arquivo novo (`seguranca_midia.conferir`; reprovado é apagado na hora): extensão de mídia; tipo
  real pelos primeiros bytes (exe/zip/script disfarçado = recusado); estrutura até o último byte (átomos do MP4, EBML
  do WebM, RIFF, páginas do OGG, quadros do MP3 com 2 KB de folga, blocos do PNG, fim do JPEG); tamanho (±10% da lista,
  máx. 300 MB); ffprobe (formato e trilha esperados, codec de mídia); sha256 (o da lista, ou o gravado no 1º download
  aprovado da mesma URL); no Windows, `MpCmdRun.exe -Scan -ScanType 3 -File <arquivo> -DisableRemediation` (código 2 =
  ameaça = recusado; sem Defender: anotado e segue). Download: só `https`, só `seguranca.hosts_permitidos` da lista
  (redirecionamento para fora = recusado), `Content-Type` de mídia, tamanho igual ao `Content-Length`.
- Animações do app: `GET /api/animacoes` → `[{id, nome, descricao, auto, dur, alvo, lugar, valor}]` (ids `contador_rs`,
  `seta`, `circulo`, `curte_segue`, `sininho`, `moldura_rec`); `GET /api/animacoes/{id}/previa.mp4?valor=&x_pct=&y_pct=&lugar=`
  → vídeo 540x960 de exemplo (cache em `dados/cache/animacoes`). Para quem monta fora do ASS (editor 1.6):
  `animacoes.gerar(id, destino, largura, altura, duracao, valor=..)` → `.mov` qtrle com transparência;
  `efeitos_prontos.listar()` / `caminho_local(id)` → itens usáveis.
- `Corte.extras: [{uid, tipo: "efeito"|"animacao", id, quando: "auto"|s, duracao?, lugar?: "alto"|"baixo",
  alvo?: {x_pct, y_pct}, valor?}]` — tempos do **vídeo pronto** (depois de tirar as pausas). Automático: som pelo tipo
  (dinheiro no valor falado, whoosh na troca de cena, suspense no começo, os outros numa reação); overlay/elemento numa
  reação depois do gancho; transição na 1ª troca de cena depois do gancho; "R$ subindo" no 1º valor em reais falado
  (com esse valor, no lugar do pop-up dele); seta/círculo numa reação; "curte e segue"/sininho terminando 2 s antes do
  fim; REC o vídeo todo. Nada visual nos 2,5 s iniciais (ou enquanto o gancho está na tela) nem nos 2 s finais; extras
  automáticos a 4 s um do outro. Som fica ~-28 LUFS (12–16 LU abaixo da fala). O que entrou vai para
  `Corte.efeitos_usados.prontos: [{uid, tipo, id, nome, categoria?, t, dur, auto, modo?}]` e `efeitos_usados.logo`;
  o que ficou de fora vira aviso em `relatorio_render.avisos`. Efeito que não abre no FFmpeg: o corte é refeito sem os
  efeitos prontos (`_sem_prontos`).
- Logo própria (G2): `GET /api/aparencia/logo/info` → `{url|null, largura, altura}`; `POST /api/aparencia/logo`
  (multipart `arquivo`: PNG/JPG/WebP até 10 MB; a borda transparente é cortada, máx. 800 px, regravada como PNG) →
  `{url, largura, altura, transparente}`; `GET /api/aparencia/logo`; `DELETE /api/aparencia/logo`. Escolhas em
  `aparencia.logo = {mostrar: false, largura_pct: 6–18 (padrão 12), posicao: "sup_esq"|"sup_dir", opacidade_pct: 70–85}`:
  canto de cima (60 px das laterais, topo em y 240; 16:9: 50 px), entra 0,2 s depois que o gancho sai; com a moldura
  REC, desce 80 px.

## Rotas da 1.4.1 (uso do dia a dia) — `cortes_app/dia_a_dia_api.py`
- **G6 diagnóstico:** `GET /api/diagnostico` → `{texto, gerado_em}` (versão, sistema, placa/encoder, disco do app, lotes
  recentes, últimos erros de `eventos.jsonl` e `app.log`). `POST /api/diagnostico/relato` (JSON `{descricao}`
  ou multipart `descricao` + `anexos` até 6 arquivos: imagem ≤ 10 MB, outros ≤ 25 MB, total ≤ 60 MB; png/jpg/webp/gif,
  vídeo/áudio curto, txt/log, pdf, zip; 400/413/415 em português) → `{id, nome, texto, pasta, zip, anexos:[{nome,
  bytes, tipo}]}`: grava a pasta `dados/relatos/relato_AAAAMMDD_HHMMSS/` com `relato.txt` (lista os anexos), `anexos/`
  (nomes saneados para o Windows) e `relato_….zip` com tudo; guarda os 30 últimos (pastas, .zip e .txt antigos
  contam juntos). `POST /api/diagnostico/relato/{id}/abrir` abre a pasta do relato no Explorador (404 fora de
  `dados/relatos`). Tudo passa por
  `diagnostico.redigir()`: sem chaves (sk-ant, github_pat, tokens, `?key=`), e-mails, telefones/CPF, nome do usuário do
  Windows, nome/@ do canal, nomes liberados e caminhos com a pasta do usuário (`C:\Users\[usuario]`).
- **G3 exportar:** `POST /api/exportar {itens: [{lote, item}], destino, com_legenda?}` → estado da cópia (400 sem itens,
  caminho relativo, destino dentro de `dados/lotes`, falta de espaço, ou C: com o app no D:). `GET /api/exportar/{id}` →
  `{id, estado: "copiando"|"pronto"|"erro"|"cancelado", destino, total, feitos, pulados, bytes_total, bytes_feitos,
  progresso, atual, erro, eta_s}`; `DELETE` cancela; `POST /api/exportar/{id}/abrir` abre a pasta de destino. Nome do
  arquivo: `AAAA-MM-DD 18h00 - título.mp4` + `.txt` com título/descrição/hashtags. Mesmo nome e tamanho = pulado.
  `POST /api/escolher_pasta?para=exportar` abre a janela de pastas só para escolher (sem contar vídeos).
- **G7 previsão aprendida:** `pipeline.status()` grava em `dados/tempos.jsonl` o tempo de cada etapa e os minutos de
  vídeo (o `status.json` ganhou `desde`, início da etapa atual). `status_real().eta_s` = mediana das últimas 8 vezes da
  etapa (s por minuto de vídeo) − o que já passou + as etapas seguintes da fase (misturado com o ritmo depois de 60%).
  `GET /api/previsao?minutos=&modo=` → `{etapas: [{etapa, segundos, n}], analise_s, render_s, aprendido, execucoes}`.
- **H1 comentário para fixar:** `GET /api/cortes` e `GET /api/lotes/{id}` (prontos) trazem `comentario_fixar` (o editado
  ou o sugerido sem IA por moldes: pergunta do resultado, Parte 1/2, finanças, dinheiro, risada, história) e
  `comentario_editado`. `PUT /api/cortes/{lote}/{item}/comentario {texto}` ("" volta para a sugestão).
- **H2 resultado do post:** `PUT /api/cortes/{lote}/{item}/resultado {views, curtidas?, comentarios?,
  compartilhamentos?, rede?}` → `{resultado_post}` (no item do plano; com `rede`, guarda por rede em `resultados_rede` e
  soma). `GET /api/resultados/pendentes` → posts com 2 a 21 dias sem resultado (`[{lote, item_id, titulo,
  miniatura_url, postado_ha_dias}]`; hora do post pelo registro de decisões ou pelo dia+horário).
  `GET /api/cortes` traz `resultado_post` e `canal`.
- **H3 vídeo para o celular (QR):** `POST /api/celular {lote, item}` → `{token, url, qr_svg, expira_em, ip, porta}` (409 se o
  PC não tem IP de rede local). O app principal continua em 127.0.0.1; o link é servido por um servidor à parte
  (`cortes_app/celular.py`, porta 8767 ou a seguinte livre) ligado ao IP da rede de casa, que só responde
  `GET /v/{token}` (página com o vídeo e "Baixar") e `/v/{token}/arquivo` (com Range), só para IPs privados, e para
  sozinho quando não há link ativo. `POST /api/celular/{token}/manter` (a janela manda a cada 15 s; sem sinal por 45 s
  ou depois de 15 min, expira: 410) e `DELETE /api/celular/{token}` (fechou a janela). QR em SVG pelo `segno` (grátis).
- **H4 marcas na gravação:** `lote.json` › `videos[i].hilights: [s]` (HiLight da GoPro: `moov/udta/HMMT` da HERO5/6 e
  `moov/udta/GPMF` › `HLMT`/`MANL` da HERO7/8+, lidos dos capítulos originais e somados à duração dos anteriores ao
  juntar). `GET /api/lotes/{id}` traz `videos[i].hilights` e `gravado_em`. Na escolha sem IA, `marcas.bonus()` soma +5
  (HiLight de a−2 a b+8 s) e +4 ("marca essa/esse/isso/aí/aqui" falado, ±5 s), no máximo +7, com a etiqueta
  "Marcado na GoPro (HiLight)".
- **H6 pacote do canal:** `GET /api/canais/{canal}/pacote` → .zip (`pacote.json` + `regras.md` + `logo/avatar.*`) com
  canal (nome, hashtags, nomes liberados, série com `dias` e `acumulado`), hotwords/tema/jeito de falar, estilo dos vídeos
  e referências (o guia, sem os vídeos); nunca chaves, senhas, cookies ou caminhos. `POST /api/canais/pacote/conferir`
  (multipart `arquivo`) → `{canal, nome, existe, regras, referencias, estilo, logo, dias_serie, dias_novos,
  dias_diferentes}`; `POST /api/canais/pacote/importar` (multipart `arquivo`, `trocar_logo`) → `{canal, criado,
  referencias, dias_atualizados, logo, regras}`. Série: dias juntados (no conflito vale o do pacote) e o acumulado
  corrigido só pela diferença (P13). Zip com outro nome de arquivo, mais de 25 MB ou de versão mais nova: 400.
- **P1/H7 estoque:** `GET /api/agenda/estoque?hoje=&agora=` → `{sobras, conflitos: [{dia, horario, itens}], mudancas:
  [{lote, item_id, titulo, motivo: "sobra"|"conflito", de, para: {dia, horario}}], sem_vaga}` (não grava). `POST
  /api/agenda/estoque {mudancas}` → `{movidos}`: grava `postar_em` e `horario` no ITEM do plano. `GET /api/cortes` usa
  `item.postar_em` antes do `postar_em` do lote no campo `dia`.
- **P2 valores:** `GET /api/lotes/{id}/valores/{item}` → `{itens: [{video, tempo, t_no_corte, ouvido, texto, frase,
  acao}], sem_transcricao}` (só transcrição já em cache). A tela grava `Corte.dinheiro_ajustes: [{video, tempo, acao:
  "tirar"|"corrigir", texto?, ouvido?}]` com o plano; o render (`valores.aplicar_render`) tira/troca o pop-up de R$ que
  cai a menos de 1,2 s do tempo convertido.
- **P3:** `GET /api/canais/{canal}/valor_ouvido?data=` → `{ouvido: {valor, texto, lote, data, frase}|null}` (valor dito perto
  de "fechamento/resultado/fechei/deu", o mais tarde do dia).
- **P4:** léxico `financas` (investi, CDB, Tesouro, caixinha, rendeu, reserva, poupança, aplicação) em todo canal e
  `estagio` (Mercedes, estágio) no tema motorista.
- **P6/P7:** `Corte.pergunta_resultado` editável na revisão; `videos[i].gravado_em` para agrupar por câmera e hora.
- **P11 disco:** `GET /api/disco` → `{livre_gb, gb_por_dia, dias_medidos, dias_restantes, copias: [{lote, nome, gb,
  tem_cartao}], copias_gb}` (média por dia de gravação das últimas 3 semanas, folga de 20 GB). `POST
  /api/disco/apagar_copias {lotes}` apaga `entrada/` e `previas/` só de lotes com todos os prontos postados (ou "não vou
  postar"); os vídeos prontos ficam.
- **P12 estilo por canal:** `GET/PUT /api/aparencia?canal=` (e `previa.png?canal=`); `DELETE /api/aparencia?canal=` = o
  canal volta ao geral. `config.aparencia_canais[canal]`; canal sem o próprio usa `config.aparencia` (o estilo de antes:
  é a migração). O canal padrão grava sempre no geral. O GET traz `canal`, `estilo_proprio` e `estilo_geral`.
  O render usa o do canal do lote (`canal_atual`).
- **Pedido para este vídeo:** `opcoes.pedido` (até 600 caracteres, limpo por `pedido.limpar_pedido`) no `POST /api/lotes`;
  vai no prompt do Claude (escolha, edição e revisor) acima das regras do canal, sem mudar as fixas. O schema ganha
  `aviso_pedido` ("Não deu para…: motivo"), que vai para `plano.aviso_pedido` (junto de `plano.pedido`). `POST
  /api/lotes/{id}/refazer_pedido {pedido}` → 202 (grava o pedido e refaz a análise com a transcrição do cache). Sem IA, o
  pedido fica guardado e não muda a escolha.
- **Microfone do pedido:** `POST /api/transcrever_pedido` (multipart `arquivo`, webm/opus, até 6 MB/~60 s) → `{texto}`.
  Transcrito no PC com o faster-whisper do app (modelo reaproveitado, pt, VAD); o áudio vai para `dados/tmp` e é apagado.
  400 (sem áudio, longo, falha) / 422 (não entendeu nada).

## Editor do corte e cortes à mão (1.6.0: E1, E2, E4, G1, H5, P14)
Rotas em `cortes_app/editor_api.py`; o render em `cortes_app/editor_render.py` (ganchos pequenos no `renderizar.py`)
e o detector de placas em `cortes_app/placas.py`. Corte sem nenhum destes campos sai exatamente como antes.

Campos novos do corte (gravados pela tela no `PUT /api/lotes/{id}/plano`, como o resto da revisão):
- `Corte.edicoes: [{id, tipo, video, inicio, fim, ligado?, ...}]` — camadas de efeito NÃO destrutivas, com tempos do
  **vídeo de origem** (como os `trechos`; o render converte pelo corte das pausas). Tipos:
  - `velocidade` `{velocidade: 0.5–2}` (a legenda já queimada e o som acompanham; o som usa `atempo`);
  - `replay` `{velocidade: 0.5–1, padrão 0.7}`: repete [inicio, fim] logo depois do fim, um pouco mais perto e com um
    clarão no começo;
  - `congelar` (0,3–3 s; `zoom_lento` padrão true = aproxima 6%): a imagem para, o som continua;
  - `zoom` `{intensidade: leve|media|forte}` (12/22/35%) e `tremor` `{intensidade}` (7/14/24 px em 1080);
  - `transicao` `{trecho: k ≥ 1, estilo: flash|preto|zoom|desfoque|glitch}`: efeito na emenda antes do trecho k (sem
    mudar a duração); tira a transição automática (chicote/J-cut) daquela emenda;
  - `pronto` `{efeito, nome, origem: "pronto"|"animacao", valor?}`: efeito pronto baixado (som entra na mistura;
    overlay/transição pelo `aplicar.modo`: screen, multiply, colorkey, lumakey…) ou animação do app (`animacoes.gerar`,
    vídeo com transparência). Arquivo que não existe/não abre: o efeito fica de fora (aviso no log), o vídeo sai.
  Ordem: desfoques (na origem) → enquadramento → congelar/zoom/tremor/transição/pronto (por baixo da legenda) → legenda →
  [vídeo montado] sons prontos e velocidade/replay (só estes dois mudam a duração; o arquivo é refeito uma vez).
  Com velocidade/replay, a música de fundo entra DEPOIS deles (nem lenta nem repetida; o abafamento segue as falas no
  tempo novo) e o "Cortar no ritmo" fica desligado naquele corte (aviso no relatório; `efeitos_usados.ritmo: false`).
  `inicios_trechos` e os tempos de `efeitos_usados` (edicoes, popups, transicoes, sfx, planos, emojis, ênfases, meme)
  ficam no tempo do vídeo final. Os avisos do editor (efeito não baixado, "R$ subindo" sem valor, música/velocidade que
  não entraram) vão para `relatorio_render.avisos`.
  `efeitos_usados.edicoes: [{id, tipo, t, dur?, estilo?, som?}]` (tempo do vídeo final) diz o que entrou.
- `Corte.desfoques: [{id, video, x, y, w, h, inicio?, fim?, motivo: tela_app|placa|rosto|outro, ligado?}]` — retângulo
  (fração do quadro de origem, já girado) borrado antes do enquadramento (fica preso à cena). Sem `inicio`/`fim` = o
  corte todo. Até 12. A prévia também sai com o borrão.
- `Corte.placas_auto: bool` (P14; sem o campo vale `config.desfocar_placas`, padrão **false**): o render procura placas
  em cada trecho (1 quadro/s, cache em `dados/cache/placas`) e borra as achadas, menos as `Corte.placas_ignoradas:
  [{video, x, y, w, h, t?}]` ("Não é placa").
- `Corte.passageiro_autorizou: bool` (lembrete "passageiro autorizou?" respondido), `Corte.manual: true` (feito em
  "Meus trechos"), `Corte.trechos_originais` (como estavam antes do 1º ajuste, quando não há `sugestao_original`).

Rotas:
- `GET /api/lotes/{id}/onda/{video}?ini=&fim=&barras=300` → `{ini, fim, duracao_video, barras: [0..1], palavras:
  [[ini, fim, texto]]}`: o volume da janela (mesma escala da linha do tempo do vídeo) e as palavras (só do cache da
  transcrição) para as alças de início/fim (E1: até 15 s além do trecho original, "grudar nas palavras").
- `GET /api/lotes/{id}/quadro?video=&t=&largura=640|960|1280` → JPEG do quadro (cache), para desenhar o desfoque e o
  recorte da vista.
- `GET /api/editor/efeitos` → `{efeitos: [{id, nome, tipo: som|overlay|transicao|elemento|animacao, modo, duracao,
  baixado, etiquetas, origem}], baixados}` (de `efeitos_prontos.listar()` + `animacoes.listar()`; sem esses módulos, a
  lista do repositório com `baixado: false`).
- `GET /api/lotes/{id}/vistas` → `{vistas: {estrada?, interior?: {video, tempo, x, y, w, h}}, videos_horizontais}`;
  `PUT /api/lotes/{id}/vistas {estrada?: {...}|null, interior?: ...}` (400 vídeo fora do lote/recorte fora do quadro;
  409 com o lote em andamento). Gravado em `lote.json` `vistas_gopro` (com o caminho do vídeo) e lido pelo render em
  `cfg["vistas_gopro"]`: plano sem rosto de vídeo deitado num corte vertical (modo pedido ≠ "cinema") usa o recorte
  9:16 da vista cujo quadro de referência mais se parece com o meio do plano (correlação de uma miniatura 64x36 em
  cinza ≥ 0,45); senão, o cinema de sempre.
- `POST /api/lotes/{id}/placas/{item}` → 202 `{estado: "procurando", progresso, placas: [], segundos_lidos, detector,
  erro}`: começa a procura em segundo plano (até 240 s do corte; detector melhor se baixado, senão OpenCV). Clicar de
  novo no mesmo corte devolve a mesma procura; outra procura rodando = 409; lote gerando vídeos/prévias = 409.
  `GET` na mesma rota acompanha: `estado: "procurando"|"pronto"|"erro"|null`, `placas: [{video, inicio, fim, t, x, y,
  w, h, nota, n}]`.
- `POST /api/lotes/{id}/meus_trechos {trechos: [{video, inicio, fim}], titulo_gancho?, tirar_pausas?, previa?: true}`
  → `{id, duracao_estimada, avisos, horario}`. Até 20 trechos de até 5 vídeos do lote. Corte novo `C{n}` aprovado, no
  1º horário livre, `manual: true`, `sugerido_por: "manual"`, `sugestao_original` com os trechos; passa pelo
  `pipeline.recalcular` (durações, "o que esconder"/bipes, partes, registro de decisões) e já pede a prévia. Gancho
  vazio = 1ª frase forte da fala (sem IA). `avisos`: abaixo de 14 s líquidos; sem horário livre (a revisão também
  avisa o "curto demais" na hora).

## Aba "Legenda" e "Buscar na fala" (1.6.2: E1, R3) — `legendas.py`, `busca_fala.py`, rotas em `editor_api.py`
Campo novo do item (corte ou `edicao`), gravado pela tela no `PUT /api/lotes/{id}/plano` como o resto da revisão:
- `legenda_trocas: [{id, video, inicio, fim, texto, original?, versao?: "ambas"|"longa"|"curta"}]` — frase da legenda
  reescrita SÓ neste vídeo, no tempo do **vídeo de origem** (como os trechos). Não mexe na transcrição nem no áudio:
  `legendas.aplicar_trocas` troca as palavras que COMEÇAM em [inicio, fim) pelas do `texto` na hora de montar a
  legenda (cortes, edição completa, versão curta, prévia, `.srt` e a fala na câmera da narração). Tempo das palavras
  novas: mesma quantidade = o tempo de cada uma; outra quantidade = a fala da frase (sem as pausas, que o "tirar
  pausas" corta) dividida pelo tamanho de cada palavra. `texto` vazio tira a frase da legenda. Palavrão escrito sai
  mascarado (C*RALHO) e a palavra trocada nunca some como "duvidosa". Bipes (`ocultar`) continuam pelo tempo: trocar o
  texto não tira bipe; palavrão novo sem bipe aparece em `palavroes_sem_bipe` e a tela oferece "Pôr o bipe" (item
  `ocultar` `{motivo: "palavrao", acao: "bipar"}`). `versao` só conta na edição com destino "os dois": "longa" não
  entra na versão curta (o item da curta leva `_render_curto: true`, de `versao_curta.item_curto`), "curta" só nela.
  Até 400 trocas, texto até 300 caracteres. Sem o campo, a legenda sai como antes.
- `POST /api/lotes/{id}/legenda {trechos, legenda_trocas?, ocultar?, curta?}` → `{linhas, sem_transcricao, canal}`. Só
  lê (nada é gravado). `linhas: [{id, video, trecho, inicio, fim, t_corte, original, texto|null, troca|null, versao,
  palavras: [{t, fim, w}], novas: [{t, fim, w}], bipe, palavroes_sem_bipe: [{t, fim, w}], sumiu}]`: uma por frase
  falada (fim de frase . ! ? …, pausa de 0,6 s ou ~64 letras), com o texto como sai na legenda (jeito de falar e
  palavrão mascarado); `t_corte` = onde a frase começa no player do editor (trechos em sequência). `canal`: o do lote
  (o "Salvar também no jeito de falar" da tela grava `config.jeito_de_falar[canal]`, só nele, uma palavra por troca).
- `GET /api/busca_fala?q=&lote=&limite=200` → `{q, consulta, resultados: [{lote, video, video_n, nome, inicio, fim,
  antes, achado, depois, frase_ini, frase_fim, cortes: [{id, horario, aprovado}]}], total, mais}`. Procura nas
  transcrições do cache (sem IA): sem acento e sem maiúscula, número escrito de qualquer jeito ("trinta mil" = "30 mil" =
  "30.000"; "duzentos" = "200"), a última palavra pode ser só o começo ("fatur"). `lote`: um id, vários separados por
  vírgula, ou vazio = todos os lotes (a tela usa o lote aberto). `frase_ini`/`frase_fim`: o pedaço sugerido para
  "Criar corte daqui" (~3 s antes até ~17 s depois, encaixado no começo/fim de frase). 400 com menos de 2 letras; 404
  lote que não existe.
- Legenda palavra por palavra (todos os estilos de blocos): o bloco nunca junta o fim de uma frase (. ! ? …, também
  com aspas depois) com a próxima nem palavras separadas por pausa maior que 0,3 s (`legendas.PAUSA_BLOCO`; antes
  0,45 s); pontuação solta vinda da transcrição ("você" + ".") cola na palavra de antes.

## Clonar voz (1.6.0) — `cortes_app/voz_api.py`
Lógica em `voz_clone.py` (perfis, fila, registro, aviso de IA), `voz_motor.py` (roda DENTRO do ambiente separado do
modelo, nunca no app) e `voz_elevenlabs.py` (opção paga). Tudo em `dados/voz/` (no D:, fora do git):
`perfis/<id>/{perfil.json, referencia.wav}`, `registro.jsonl`, `estado.json`, `segredos.json` (chave/tokens da
ElevenLabs) e `motor/<motor>/` (Python + PyTorch + modelo, instalado sob demanda).

- `GET /api/voz` → `{consentimento, aviso_descricao, preferencias{provedor, motor, formato, velocidade},
  motor{motores[{id: chatterbox|voxcpm2, nome, licenca, monetizado, descricao, velocidade, tamanho_gb, baixar_gb,
  exemplo_url, precisa_texto_ref, ram_gb, instalado, rtf}], instalacao{rodando, etapa, progresso, erro},
  livre_gb}, perfis[], tarefas[], elevenlabs{...}, voicestudio{...} (= `GET /api/voz/voicestudio`),
  voicestudio_app{...} (= `GET /api/voz/voicestudio/app`), vcredist{...} (= `GET /api/voz/vcredist`), limites}`.
- `PUT /api/voz/preferencias` `{provedor: local|elevenlabs|voicestudio, motor: chatterbox|voxcpm2, formato: wav|m4a,
  velocidade}`.
- `POST /api/voz/motor/{id}/instalar` (recusa sem espaço: precisa de `tamanho_gb + 1` GB; **428** no Windows sem o
  Visual C++ da Microsoft: instale antes pelo `/api/voz/vcredist/instalar`) · `DELETE /api/voz/motor/{id}`.
- Visual C++ Redistributable (1.6.1; `cortes_app/vcredist.py`; exigido pelos modelos de voz, pelo VoiceStudio, pela
  transcrição e pelo detector de placas): `GET /api/voz/vcredist` → `{windows, falta, faltando[], registro, tamanho_mb,
  explicacao, sem_ele, rodando, etapa, erro, reiniciar, codigo}` (fora do Windows `falta` é sempre false).
  `POST /api/voz/vcredist/instalar {confirmo: true}` (400 sem `confirmo`) baixa de aka.ms, confere a assinatura da
  Microsoft e instala com /install /passive /norestart em segundo plano; acompanhe pelo GET (`rodando`, `erro`,
  `reiniciar`). É o único item que fica no disco C: do Windows, fora da pasta do app.
  A instalação roda em segundo plano (uv venv + uv pip install + download do modelo); acompanhe por `GET /api/voz/motor`.
- Perfis: `GET /api/voz/perfis`; `POST /api/voz/perfis` (multipart: `arquivo`, `nome`, `consentimento="true"`,
  `inicio?`; **403 sem consentimento**, antes de guardar o áudio; aceita 6–60 MB de áudio ou vídeo; guarda WAV mono
  24 kHz de até 30 s sem silêncio nas pontas); `PUT /api/voz/perfis/{id}` `{nome?, ref_texto?}`;
  `DELETE /api/voz/perfis/{id}` (o registro continua); `GET /api/voz/perfis/{id}/referencia` (WAV);
  `GET /api/voz/exemplo/{motor}` (MP3 "Ouvir exemplo"; 404 antes de existir) e `POST /api/voz/exemplo/{motor}` (gera o exemplo NESTE PC com a voz padrão do modelo, sem referência; 409 antes de instalar; também roda sozinho no fim da instalação; acompanhe por `motores[].exemplo_estado`); `POST /api/voz/perfis/{id}/elevenlabs` (manda a gravação para a ElevenLabs e guarda o voice_id; usa a chave; só com o
  login → erro "precisa_chave", porque o MCP da ElevenLabs não tem ferramenta de clonar).
- `POST /api/voz/estimar` `{provedor, motor, texto}` → `{caracteres, fala_s, tempo_s?}` (local) ou
  `{..., creditos, confirmar}` (ElevenLabs: 1 crédito/letra no `eleven_multilingual_v2`).
- `POST /api/voz/gerar` `{perfil, texto (≤ 5000), provedor, motor?, formato, velocidade 0,8–1,25, destino:
  "downloads" | "lote:<id>", confirmado?}` → tarefa `{id, estado: na_fila|gerando|pronto|erro|cancelado, progresso,
  mensagem, arquivo, url, duracao, erro, via: chave|login|null, semente, conferencia}`. `semente` (opcional) dá outra
  leitura do mesmo texto ("Gerar de novo"). `conferencia` = `{wer, faltou[], sobrou[], ouvido, aviso}`: o Whisper do app
  ouve a fala pronta e compara com o texto (números por extenso = algarismos, "R$"/"reais" e "km" ignorados);
  `aviso` quando passa de 12% de palavras diferentes com 2 ou mais erros; `null` se não deu para conferir. O VoxCPM2
  gera frase por frase e só com a referência (com o texto inteiro pulava palavras; no modo de continuação emendava o
  fim da gravação na frase) e precisa de ~8 GB de RAM livre (sem isso, 507 com a explicação); o Chatterbox gera em
  blocos de até 240 letras. ElevenLabs acima de 1000 letras sem `confirmado` → 402.
  Saída: `<pasta de downloads>/Voz clonada/` ou `dados/lotes/<id>/voz_ia/`, volume −16 LUFS. O texto é dividido em
  frases; a velocidade local é `atempo` (não muda o tom).
- `GET /api/voz/tarefas` · `POST /api/voz/tarefas/{id}/cancelar` · `GET /api/voz/arquivo?caminho=` (só arquivos do
  registro) · `POST /api/voz/mostrar {arquivo}` (Explorador) · `GET /api/voz/registro?limite=`.
- `POST /api/voz/narracao {arquivo, lote?}`: confere o arquivo com `narracao.validar_arquivo` (import tolerante) e
  marca o lote (`voz_ia.json`). O lote também conta como "voz clonada" se a narração dele (`narracao.json`) for um
  arquivo do registro.
- **Aviso de IA:** `voz_clone.descricao_com_aviso(descricao, lote)` (chamado no `pipeline.renderizar` e na agenda de
  postagem) põe "Aviso: conteúdo gerado/alterado por IA (...)" no fim da descrição, uma vez só.

VoiceStudio (`voz_voicestudio.py` = cliente da API dele; `voz_voicestudio_local.py` = instalado e ligado pelo app):
- `provedor: "voicestudio"` em `/api/voz/gerar`, com `motor_vs` (id do modelo dele) e `ciente_licenca`. Modelo não
  comercial ou de licença desconhecida sem `ciente_licenca` → **428** com a explicação; a tarefa traz
  `licenca{texto, comercial, aviso}` e o registro grava `licenca`/`aviso_licenca`. A voz é criada no VoiceStudio sozinha
  na 1ª fala (`POST /elevenlabs/v1/voices/add` dele) e guardada no perfil; a fala vem de
  `POST /elevenlabs/v1/text-to-speech/{voz}` (model_id, language_code "pt", seed, voice_settings.speed).
- `GET/PUT/DELETE /api/voz/voicestudio` (`{url?, chave?, motor?}`; chave nunca volta, só mascarada) e
  `POST /api/voz/voicestudio/testar` → `{motores[{id, nome, licenca, comercial}], vozes[]}`.
- Dentro do app: `GET /api/voz/voicestudio/app` → `{instalado, instalacao{rodando, etapa, progresso, erro}, ligado,
  iniciando, dispositivo, gpu, tag, tamanho_gb}`; `POST .../app/instalar {gpu}` (428 no Windows sem o Visual C++; baixa a TAG do codeload.github.com,
  confere o zip, `uv sync --locked --no-group cuda --group cpu`; com `gpu` no Windows tenta a receita ROCm dele e cai
  para CPU); `POST .../app/ligar` / `.../app/desligar`; `DELETE .../app`. O motor liga sozinho no 1º pedido
  (uvicorn escondido no 127.0.0.1, porta livre, chave aleatória), desliga após 10 min parado, e um processo que sobrou
  de outra sessão é fechado (`processo.json`).
- `GET /api/voz/voicestudio/modelos` (catálogo dele com licença) e `POST /api/voz/voicestudio/modelos/instalar
  {repo_id, aceito}` (428 enquanto a licença do modelo não for aceita).

ElevenLabs (nunca devolve a chave nem tokens; só `tem_chave` e `chave_mascarada` "sk_…abcd"):
- `GET /api/voz/elevenlabs`; `PUT /api/voz/elevenlabs/chave {chave}`; `DELETE /api/voz/elevenlabs/chave`;
  `POST /api/voz/elevenlabs/testar` (GET /v1/user/subscription, não gasta crédito) → `{ok, conta{plano, usados, limite,
  restantes, renova_em, pode_clonar}}`; `GET /api/voz/elevenlabs/saldo`; `GET /api/voz/elevenlabs/vozes`.
- Login (OAuth 2 + PKCE S256, cliente público por CIMD): `POST /api/voz/elevenlabs/entrar` → `{url}` (abrir no
  navegador); a ElevenLabs volta em `GET /api/voz/elevenlabs/retorno?code&state` (página "pode fechar"). Tokens
  renovados sozinhos; `POST /api/voz/elevenlabs/sair` revoga e apaga. `POST /api/voz/elevenlabs/conferir_login` lista
  as ferramentas do MCP (`https://api.elevenlabs.io/v1/mcp`, JSON-RPC por HTTP) e diz se dá para clonar pelo login.
  O `client_id` é o endereço do `docs/elevenlabs-client.json` publicado (constante `voz_elevenlabs.CLIENT_ID_URL`,
  ou a variável `CORTES_ELEVENLABS_CLIENT_ID`); **o login só funciona depois que esse JSON estiver no ar nesse
  endereço** (de preferência servido como `application/json`, ex.: GitHub Pages).
- Erros da ElevenLabs em português: chave recusada (401), sem créditos (402), plano sem clonagem/limite de vozes
  (403), sem permissão na chave (403), ocupado (429).

### Detector de placas melhor (opcional, AGPL-3.0, baixado à parte)
`cortes_app/placas_ia.py`: YOLOv11 de placas (`morsetechlab/yolov11-license-plate-detection`, commit fixado; "s" 38 MB =
padrão, "n" 10 MB = rápido) no onnxruntime (CPU). Nunca no repositório nem no instalador: baixado só depois do aviso da
licença para `dados/modelos/placas/`, conferido (tamanho, sha256 fixado, onnxruntime rodando) e registrado em
`verificado.json` (com os ms por quadro medidos no PC). Com ele baixado e `config.placas_ia` (padrão true), o
`placas.placas_do_trecho` usa ele (a cada 5 quadros, caixa com 25%/35% de folga, segura ±14 quadros, grupos de até 4
detecções; filtro: nota ≥ 0,40, proporção 1,7–6,5, até 45% da largura e 12% da altura); se falhar, cai no simples. Cache
por vídeo/trecho/detector. As trilhas dele vêm com `fonte: "ia"`.
- `GET /api/placas_ia` → `{instalado: "n"|"s"|null, ligado, licenca, aviso, padrao, variantes, ms_por_quadro,
  segundos_por_minuto, baixando, progresso, erro}`; `POST /api/placas_ia/baixar {variante, aceito: true}` → 202 (400 sem
  `aceito`); `PUT /api/placas_ia {ligado}`; `DELETE /api/placas_ia`. `POST .../placas/{item}` traz `detector`.

## Destino e versão curta até 2:59 (1.6.1, D1) — `cortes_app/curta_api.py` + `versao_curta.py`

Só na **Edição completa** (os cortes já ficam abaixo de 1min30).

- `POST /api/lotes` aceita `opcoes.destino`: `"youtube"` (padrão, sem limite; não é gravado), `"curto"` (Reels, TikTok e
  Shorts, até 2min59) ou `"os_dois"`. Outro valor → 400; em lote de cortes é ignorado.
- `POST /api/narracao/sugerir` devolve também `destino_sugerido`: `"curto"` para "já montado" de até 6 min, senão `"youtube"`.
- `GET /api/lotes/{lote}/versao_curta` → `{destino, nomes, limite: 179, versao_curta, pedacos, arquivo_curto: bool,
  duracao_curta}`. 400 se o lote não é de edição; 404 se não existe.
  - `versao_curta = {limite, total_longo, total_curto, removidos: [{id, ini, fim, texto, motivo, devolvido}], aviso,
    sugestao?: {id, texto, ini, fim}}`. Tempos na linha do tempo do vídeo longo (s). `aviso` só quando passa de 2:59;
    `sugestao` é o próximo pedaço mais fraco que faria caber.
- `PUT /api/lotes/{lote}/versao_curta` com `{destino?, devolver?: id, tirar?: id, refazer?: true}`. Trocar o destino ou
  `refazer` recalcula a escolha automática (o que foi devolvido continua devolvido). `tirar` aceita um pedaço que não
  estava na lista (a sugestão). Abertura (primeiros ~10 s) ou id desconhecido → 400; lote processando → 409.
- `POST /api/lotes/{lote}/versao_curta/gerar` (202): botão "Gerar versão curta" do Publicar; passa `youtube` para
  `os_dois` e gera de novo.
- O que sai: frases/blocos inteiros, do mais fraco ao mais forte (bordões repetidos, enchimento, silêncios longos, imagem
  parada/escura, desvios sem número nem emoção, desvio depois do resultado). Protegidos: abertura, frases com valores
  (R$, km, horas, meta), o fechamento, pontes ("Parte", promessa) e falas na câmera. Nunca acelera a fala nem enche.
  Vídeo e narração saem juntos; legenda, bipes, placas e música seguem a linha do tempo nova. O render continua pedaço
  por pedaço (um processo do FFmpeg por trecho, nunca vários trims da mesma entrada num filtro só).
- Arquivos: `curto` → `{nome}_reels.mp4`; `os_dois` → `{nome}_youtube.mp4` e `{nome}_reels.mp4`. Campos do servidor no
  item: `destino`, `versao_curta`, `arquivo_curto`, `duracao_curta`.
- Prontos e `GET /api/cortes`: com "os dois", o item aparece duas vezes com o mesmo `item_id` e `versao: "longa"` /
  `"curta"`. A longa usa `redes_edicao`, a curta `redes_cortes` (cada uma com o seu `postado_em`). Cada entrada traz
  `formato` (`vertical`/`horizontal`): a versão curta de um 16:9 sai em pé, então a curta usa `formato_curto`.
  `descartado` ("Não vou postar") é de cada versão: `PUT /api/cortes/{lote}/{item}` com `{descartado, versao: "curta"}` grava
  `descartado_curta` (lote antigo sem ele: vale o `descartado` do item).
- Campos do servidor no item (a tela não grava): `formato_curto` (formato da versão curta gerada) e `descartado_curta`.

## Capítulos, barra de progresso, capa e música (1.6.2: R2, R4) — `capitulos.py`, `capitulos_api.py`, `barra_progresso.py`, `capa.py`

- `GET /api/lotes/{lote}/capitulos` (só edição; cortes → 400, lote inexistente → 404) →
  `{ligado, real, lista: [{chave, t, titulo, auto, removido}], validos: [{t, titulo}], aviso, texto, duracao, destino,
  sem_capitulos_no_destino, regras}`. `real` = tempos do vídeo gerado (`inicios_trechos`); senão a estimativa da tela.
  `validos` é o que vai na descrição: vazio se desligado ou fora das regras do YouTube (0:00 primeiro, 3 ou mais, cada um
  com 10 s ou mais; capítulo curto se junta ao anterior). `chave` = título automático (estável entre renders).
  Títulos sem IA: nome do capítulo do roteiro (arco do dia, `textos.capitulo`); sem nomes, um capítulo por vídeo
  gravado, com título das palavras do criador (palavrão mascarado). Nunca "Trecho N". Destino `curto`: sem capítulos.
- `PUT /api/lotes/{lote}/capitulos` com `{ligado?: bool, renomear?: {chave, titulo}, remover?: chave, devolver?: chave,
  restaurar?: true}` (título vazio volta ao automático; tirar um capítulo junta ele ao anterior). Grava em
  `edicao.capitulos_ajustes = {ligado, nomes, removidos}`. Vídeo já gerado: refaz `descricao_final` e a agenda na hora.
  Chave desconhecida → 404; tipo errado → 400; lote processando → 409.
- Render: a descrição final ganha os capítulos (sem duplicar um bloco que já esteja no fim); `capitulos_aviso` no item.
- Aparência: `barra_progresso = {mostrar: false, posicao: "baixo"|"topo", cor: "#F5C518", so_longos: true}` (por canal,
  como o resto do estilo). Só vídeos em pé, nunca na prévia; `so_longos` = só com 65 s ou mais. 16 px a 1080 de largura,
  colada na borda, trilho preto 45% + a cor entrando em `x=-w+W*t/D`, por cima da legenda e antes da tela final.
- `GET /api/lotes/{lote}` → cada vídeo traz `hdr: bool` (original HDR; o app converte em todo render). A revisão mostra o
  selo "Cor do celular corrigida (HDR)".
- Capa: o `.jpg` da edição (longa e `…_reels.jpg`) e a `…_miniatura.jpg` saem de um quadro do ORIGINAL (sem legenda, cor
  SDR), escolhido entre ~10 momentos: rosto, nitidez, volume da fala por perto e o `momento_thumbnail` do roteiro;
  quadro escuro nunca. Versão em pé de um 16:9: recorte 9:16 seguindo o rosto. Erro: volta ao quadro de 1 s do pronto.
- Narração: estado `original_mais_baixo: bool` (padrão false; `PUT /api/lotes/{lote}/narracao`). Com música de fundo, o
  som original desce mais 4 dB; o total continua em -14 LUFS / -1,5 dBTP.
- Música em laço: transição de 0,4 s (antes 1,5 s). Faixa com batida clara (`ritmo`, confiança ≥ 0,15 e 8+ batidas): a
  volta seguinte entra na batida (período = número inteiro de batidas). Sem batida: transição fixa, sem erro.
- `GET /api/fila/previsao` → `{termina: "04:10"|null, segundos, cabe: bool, limite: "07:00", aprendido, por_lote:
  [{lote, segundos, termina}]}`: quando a fila da noite termina, pelo tempo medido neste PC (`dados/tempos.jsonl`) ou a
  estimativa; inclui a versão curta de "Os dois". O Estúdio soma "+ ~N min para a versão curta" no tempo estimado.

## Rodada 1.4.1 de 15/12 (decisões no CLAUDE.md)
- `GET/PUT /api/canais/{canal}/opcoes` → `{opcoes: {bipe_palavrao, desfocar_placas, atraso_narracao_s,
  giria_transcricao}, padroes?}`. Padrões: Danilo `true/true/0.3/true`; outros canais `false/false/0.3/false`.
  Canal sem o valor próprio herda o antigo `desfocar_placas` geral (migração). `atraso_narracao_s` preso em ±3 s;
  valor de tipo errado = 400. O pipeline põe os valores em `cfg` (vale para cortes, edição, Misto e narração).
- Palavrão com bipe em todos os modos: item do `ocultar` `{video, inicio, fim, motivo: "palavrao", acao: "bipar",
  texto}` (aparece em "O que o app fez" e é desfeito pelo `ocultar_liberado` de sempre); legenda mascarada (C*RALHO).
- `placas_borradas: N` no item do plano e em `relatorio_render` (selo "N placas desfocadas · conferir").
  As placas são borradas 1,75 s antes da 1ª detecção e depois da última; o detector simples lê 2 quadros/s.
- `GET /api/previsao?minutos=&modo=&canal=` soma a etapa `{etapa: "placas", segundos, n: 0}` ao render quando o
  canal borra placas e o histórico deste PC ainda não tem renders com placas.
- Downloads (`GET /api/downloads`): `arquivos` = só os vídeos; `audios: [caminho]`; `sugestao_narracao:
  {video, narracao} | null` (pasta do Drive com 1 vídeo + 1 áudio); pasta só com áudio não dá erro (`audio: true`).
- `POST /api/celular/dia` `{data?: "AAAA-MM-DD"}` → `{token, url, qr_svg, expira, expira_em, ip, porta, itens: [{titulo,
  descricao, hashtags, comentario, horario, video_url}]}` (um QR para os vídeos prontos do dia; 404 sem vídeo;
  manter/fechar pelas rotas de sempre com o mesmo token). A página do celular tem "Baixar" e "Copiar".
- Sugestões (`plano.sugestoes`): `marcado_pelo_criador: {tempo, hora, tipo: "hilight"|"falado"}` (etiqueta "Você
  marcou este momento"): toda marca da GoPro ou "marca essa" fora dos cortes vira pelo menos uma sugestão.
- `GET /api/lotes/{id}/vistas` devolve `origem: {de: "ultima_vez", camera} | null`; vista vinda de outro lote tem
  `video: null, de_outro_lote: true`. `opcoes.vistas_ultima_vez: false` no Estúdio recusa as da última vez.
- Pacote do canal: leva `logo/logo.png`, `vistas/*.jpg` (+ `vistas` no pacote.json) e a `censura`; o resultado da
  importação traz `logo_png` e `vistas`. Meta do dia: `selo_serie.dias_em {dia: timestamp}`; no mesmo dia vale o
  anotado por último.

## Canais e originais (1.7.4) — `canais_api.py`, `pipeline.originais_sumiram`, `privacidade.tem_contato`
- `POST /api/canais {nome, padrao?}` e `POST /api/boas-vindas {nome_canal, seu_nome?}`: o nome digitado vai para
  `identidade.nome` ("Nome que aparece no vídeo") e `identidade.marca_dagua` (até 40 letras, sem partir palavra);
  `identidade.arroba` fica `""`. Os dois só entram no vídeo se a pessoa ligar a identidade ou a marca d'água.
- "SEU CANAL" e "@seucanal" (o provisório até a 1.7.3) vão como `""` em `GET /api/config`, `/api/canais`,
  `/api/canais/{id}/detalhes` e `/api/aparencia`. O que está gravado num canal antigo não muda. Única exceção: marca
  d'água já LIGADA com "SEU CANAL" continua indo assim, para a tela avisar.
- Marca d'água de canal que segue o estilo geral: a `identidade.marca_dagua` dele (se vazia, a do estilo geral).
- `Lote.originais_apagados`: true só se algum vídeo listado não existe mais no disco (a marca do `lote.json` só vale no
  lote sem vídeos listados).
- `PUT /api/lotes/{lote}/capitulos` confere a `chave` com a mesma lista do GET (nomes tirados da fala).
- `opcoes.pedido` no prompt do Claude: "PEDIDO DE QUEM CUIDA DO CANAL"; no canal de motorista, "PEDIDO DA DONA DO CANAL".
- Fim da análise (`mensagem`): "5 cortes sugeridos (2 com mais de 1 min)…"; canal que não pede corte longo: "5 cortes
  sugeridos…".
- `privacidade.tem_contato(texto)`: celular (junto, com o 9 separado ou com pontos), telefone fixo ou e-mail; para o que é
  escrito e público. O bipe vale para o celular; fixo e e-mail não ganham bipe.

## Erros
Respostas de erro: status 4xx/5xx com `{detail: "mensagem em português"}`.

## PC leve, cópia leve e fila da noite (1.6.1, L2-L4) — `leve.py`, `copia_leve.py`, `fila.py`, `fila_api.py`
- Config: `pc_leve` (false), `copia_leve` (true), `fila_noite_hora` ("01:00"; inválida vira "01:00").
- PC leve: `pipeline.iniciar_em_segundo_plano` passa `CORTES_PC_LEVE=1` e (Windows) `BELOW_NORMAL_PRIORITY_CLASS`; o
  processo de fundo baixa a própria prioridade (nice 10 no Linux) e os FFmpeg herdam. `midia.rodar` acrescenta
  `-threads N` / `-filter_threads N` (N = metade dos núcleos) e o Whisper usa `cpu_threads` = N quando está no automático.
  Análise e render seguram a "vez" (`dados/pc_leve.vez`, trava do sistema, some se o processo morrer): o segundo espera
  com o status `na_fila`/`renderizando` e a mensagem "Na fila (modo PC leve)…". Prévias não esperam.
- Cópia leve: `rostos._quadros` (rostos, trocas de cena e o leitor das placas) lê `copia_leve.para_ler(...)`: cópia
  H.264 do trecho (lado menor 720, SDR 8 bits pelo `midia.filtro_sdr`, 1 quadro-chave/s, sem áudio) quando o vídeo
  passa de 720p, o trecho tem 8 s ou mais e a cópia é pelo menos do tamanho pedido (o detector simples de placas em
  vídeo em pé lê 960 px e por isso lê o original). Frações do quadro iguais às do original; tempo deslocado por `a0`.
  Render e prévia de cortes preparam uma cópia por vídeo cobrindo os pedaços do corte (até 5 min). Pasta
  `dados/tmp/copia_leve`, nome `<id>_<a0 ms>_<b0 ms>_<w>x<h>.mp4`; apagada no fim do render e após 48 h sem uso.
- Fila da noite (`dados/fila_noite.json`): janela da hora escolhida até 6 h depois; um por vez e só com nada pesado
  rodando; vigia de 20 s no servidor. Com a fila pendente o app não fecha sozinho quando a janela fecha.
  - `POST /api/lotes` com `quando: "noite"` → `{id, noite}`: o lote fica com a etapa `agendado`.
  - `POST /api/lotes/{lote}/renderizar` com `quando: "noite"` → `{ok, noite}` (o lote fica como está); sem ele, gera
    agora e tira o lote da fila. `reanalisar` também tira.
  - Conferências do "Gerar" (as da revisão: originais apagados, nenhum corte, cortes longos abaixo da regra, horário
    vazio, horário repetido): `POST /api/fila/{lote}/conferir {itens?, so_fortes?}` → `{bloqueios, avisos}`. Pôr o render
    na fila exige `avisos_aceitos` com todos os avisos (senão 409 `{detail: {mensagem, avisos}}`); bloqueio → 400. O
    item guarda `conferencia {assinatura, avisos_aceitos, so_fortes}`. À noite confere de novo: bloqueio não gera, tira
    da fila, manda evento `nivel: "erro"` ao sino e deixa `avisos: [{lote, nome, texto, quando}]` no `GET /api/fila`
    (tela Hoje) até `DELETE /api/fila/avisos/{lote}`; aviso novo com os cortes mudados gera e manda evento informativo.
  - `GET /api/fila` → `{hora, comeca, na_janela, itens: [{lote, nome, etapa, posicao, n_itens}], rodando, pc_leve,
    pc_leve_ocupado}`. `POST /api/fila/{lote} {etapa: "analisar"|"renderizar", itens?}` (409 se processando; render
    com as conferências do "Gerar"). `POST /api/fila/{lote}/agora` (202; 404 fora da fila; 409 se o lote já está
    sendo processado: sai da fila). `DELETE /api/fila/{lote}` (análise que nunca rodou vai para a etapa `parado`,
    "Não começou", sem erro, com "Analisar agora" na tela = `POST /api/lotes/{lote}/reanalisar`; senão volta ao estado
    de antes).
  - Etapas novas do lote: `agendado` (análise esperando a fila da noite) e `parado` (tirado da fila antes de
    analisar). Nenhuma das duas é "em andamento" (`ETAPAS_ATIVAS`).
  - À noite, no modo PC leve, o processo recebe `CORTES_NOITE=1`: prioridade baixa, mas sem o limite de núcleos.
  - `GET /api/lotes` e `GET /api/lotes/{lote}` trazem `noite: {etapa, hora, comeca, posicao} | null`.

## PC, placa de vídeo e fila da noite (1.6.2) — `pc_api.py`, `placa_video.py`, `abrir_com_windows.py`, `noite_auto.py`, `fila.py`
- Config: `usar_placa_video` (false), `pc_leve_sugerido` ("" | "ligar" | "agora_nao"); `pacote_importado_em` é gravado
  ao importar um pacote do canal.
- Placa de vídeo (DirectML, só Windows; AMD, NVIDIA e Intel): o componente `onnxruntime-directml` é instalado sob pedido
  em `dados/componentes/onnxruntime_directml` (`uv pip install --target ... --no-deps --require-hashes`, versão fixada
  `onnxruntime-directml==1.20.1` com o sha256 do wheel cp312 do Windows), fora do `requirements.txt`. Instalar e apagar
  recusam (409) com lote rodando ou o teste da placa rodando.
  Com `usar_placa_video` e o componente, `placas_ia._sessao` põe a pasta na frente do `sys.path` antes do primeiro
  `import onnxruntime` e abre a sessão com `DmlExecutionProvider`; qualquer falha (abrir, rodar) volta ao processador e
  fica só no log (`placa_video.registrar_falha`). YuNet (rostos) usa o OpenCV DNN, não o onnxruntime: continua no
  processador. Whisper com Vulkan (whisper.cpp) fica para a próxima versão.
  - `GET /api/placa-video` → `{windows, componente, instalando, erro_instalar, ligado, em_uso, testando, teste_desde,
    erro_teste, ultimo_teste, resumo: {frase, recomendado, detalhe_detector, detalhe_exportacao, pc_lento, driver_velho,
    driver}, falhas_recentes}`. `PUT /api/placa-video {ligado}` (400 sem o componente). `POST /api/placa-video/instalar`
    (202). `DELETE /api/placa-video/componente`. `POST /api/placa-video/testar` (202; 409 com trabalho rodando): processo à
    parte `python -m cortes_app.placa_video testar dados/placa_video.json` com um vídeo sintético (lavfi, apagado no fim):
    detector processador × placa (iguais = mesma quantidade de placas por quadro, IoU ≥ 0,7, nota ±0,05) e exportação
    `libx264` × `h264_amf/nvenc/qsv` (SSIM ≥ 0,93). `GET /api/placa-video/relatorio` → `{texto}` (redigido).
- `GET /api/pc` → `{hardware: {nucleos, nucleos_fisicos, ram_gb, processador}, modesto, sugerir_pc_leve: ""|"medido"|
  "ficha", abrir_com_windows: {suportado, ligado}, primeiros_passos: {tem_foto, pacote_importado, teste_feito,
  pc_lento}}`. Sugere uma vez só; com teste feito vale o MEDIDO (exportação 1080p < 20 q/s ou detector > 400 ms), sem
  teste vale a ficha (≤ 4 núcleos físicos ou ≤ 8 GB). `POST /api/pc/sugestao-pc-leve {resposta: "ligar"|"agora_nao"}`.
- `PUT /api/pc/abrir-com-windows {ligado}`: atalho `Destaq.lnk` (1.7.0; antes `Estúdio de Cortes.lnk`, que conta como ligado e é trocado ao abrir o app; desligar apaga os dois) na pasta Inicializar do APPDATA ORIGINAL
  (`CORTES_APPDATA_ORIGINAL`), com `-m cortes_app.inicio --ao-ligar`; 400 fora do Windows. Aberto assim na janela da
  fila com lote pendente: `retomar` ganha `auto_em` (agora + 60 s); a fila espera a resposta e, sem resposta, continua
  sozinha (só roda depois que alguém entra no Windows). "noite" nessa contagem pausa a fila até o fim da janela (`pausa_ate`).
- Atualização: `POST /api/atualizacao/instalar` com vídeo/análise/download rodando, lote da fila rodando ou na hora da
  fila com lote esperando → 409 `{detail: {mensagem, pode_esperar: true}}`; com `{quando_terminar: true}` → `{esperando}`
  e o app atualiza sozinho quando ficar livre. `GET|DELETE /api/atualizacao/espera`.
- "Analisar e gerar à noite": `POST /api/lotes` com `quando: "noite_gerar"` (ou `POST /api/fila/{lote} {etapa:
  "analisar", gerar_depois: true}`). Quando a análise termina, `noite_auto.aprovar` parte dos cortes `aprovado` do plano
  (nunca `sugestoes`), tira os que pedem confirmação (`exige_consentimento` sem `consentimento_confirmado`; 2+ rostos em
  30% do trecho, ou sem medida de rostos, sem `passageiro_autorizou`/desfoque do próprio corte/cena encenada; palavras
  de transmissão com direitos). A presença de rostos vem de `rostos.json` do lote (gravado na análise). Na edição completa
  vale o mesmo para a edição inteira, completa com
  reservas e exige `cortes_por_lote` cortes com `cortes_longos` ≥ `duracao_longa_min`. Fechou: marca
  `aprovado_pelo_app`, refaz os horários e põe a geração no começo da fila (pode passar 3 h da janela); não fechou ou a
  conferência do "Gerar" bloqueou: não gera, aviso na tela Hoje e evento no sino. `aprovado_pelo_app` aparece em
  Prontos (`GET /api/lotes/{lote}` › `prontos`) e na biblioteca (`GET /api/cortes`); "Gerar agora" depois da revisão
  tira o selo. Itens e `noite` ganham `gerar_depois`.
- `POST /api/fila/{lote}/agora` → `{ok, esperando}`: com outra tarefa da fila rodando, o lote vai para o começo da fila
  (com `agora`) em vez de começar junto. Atualizar para a fila (`fila.parar_vigia`) antes de trocar o programa.
- `GET /api/fila` ganha `relatorio: {quando, lotes: [{lote, nome, etapa: "gerou"|"so_analisou"|"erro", feitos,
  falhas: [{id, titulo, motivo}], conferir: [...], erro}]} | null` ("O que a noite fez"; `DELETE /api/fila/relatorio`),
  `retomar: {desde, lotes} | null` e `agora`.
- Depois de reinício: o app grava `visto` (a cada 5 min com fila pendente). Ao abrir, se passaram 5 min ou mais da
  janela com o app fechado (ou o que rodava morreu no meio: volta para o começo da fila), grava `retomar`.
  `POST /api/fila/retomar {quando: "agora"|"noite"}`: "agora" deixa a fila rodar fora da hora por 6 h (sem
  `CORTES_NOITE`).
- `inicio.py` (vaga ocupada): só fecha um Estúdio que não respondeu nem numa última conferida de 15 s. Sem dono no
  `app.pid`, procura `python[w] -m cortes_app.inicio` do mesmo usuário, aberto há mais de 150 s (nunca o pipeline, o
  VoiceStudio nem outro clique esperando a vez) e oferece "Fechar o Estúdio preso e abrir de novo"; acesso negado
  (administrador) explica o Gerenciador de Tarefas. `app.pid` é gravado de forma atômica, com novas tentativas.
- Diagnóstico (`GET /api/diagnostico`): também ficha do PC, teste da placa, fila da noite e as últimas linhas do
  `dados/app.log` e do `tmp/atualizacao.log`, tudo redigido.

## Cores do app (fundo claro, escuro ou igual ao Windows)
- `GET|PUT /api/config` › `fundo_interface: "escuro"|"claro"|"windows"` (padrão "escuro", também para quem atualiza; valor
  estranho vira "escuro"), junto com `tema_interface: "brasa"|"faixa"|"painel"|"grafite"` (na tela: Brasa, Mel, Menta,
  Grafite; os ids não mudam). A tela grava só estas duas chaves, na hora da escolha, sem mexer no resto do formulário.
- `GET /` (e qualquer endereço de tela) já sai com `<html data-tema="..." data-fundo-escolhido="...">` e com o
  `<meta name="color-scheme">` certo no começo do `<head>`, escritos por `pagina_tela.py` a partir do `config.json`, com
  `Cache-Control: no-cache`. O `<script>` do começo do `index.html` lê isso antes do CSS e põe `data-fundo="claro"|"escuro"`
  ("windows" = `prefers-color-scheme`), para o primeiro desenho já sair na cor certa. Config ilegível ou valor estranho: não
  escreve nada (vale o que o navegador lembra, ou Brasa no escuro). Não ponha um `color-scheme` fixo no `index.html`: é ele que
  pinta a janela enquanto o CSS não chega, e a página piscaria.
- Modo de exemplo: `?mock=1&tema=faixa|painel|grafite|brasa&fundo=claro|escuro|windows`.
- Tela nova: o guia das cores está no topo de `web/src/index.css`. `tests/unit/test_cores_das_telas.py` reprova cor fixa e par
  ilegível; `node web/medidor/medir.mjs --dist web/dist` mede o contraste em todas as telas, nas 4 cores e nos 2 fundos
  (com `--mouse`, como fica com o mouse em cima dos botões).
