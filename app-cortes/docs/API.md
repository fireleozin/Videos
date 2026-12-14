# API local do Estúdio de Cortes (contrato entre o motor Python e a interface web)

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
- Nomes: `config.canais[i].nomes_liberados: [str]` nunca são bipados. `GET/POST /api/canais/{canal}/nomes_liberados`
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

## Erros
Respostas de erro: status 4xx/5xx com `{detail: "mensagem em português"}`.
