// Tipos do contrato em docs/API.md. Campos marcados com "EXTRA" não estão no contrato original:
// são pedidos da interface ao backend (listados no relatório da interface).

// ------------------------------------------------------------------ Sistema
export interface Disco {
  nome: string
  livre_gb: number
  total_gb: number
}

export type AcessoClaude = 'assinatura' | 'api' | 'offline'

export interface EstadoClaude {
  modo: AcessoClaude
  claude_code_instalado: boolean
  claude_code_logado: boolean
  tem_chave: boolean
}

export interface Sistema {
  versao: string
  /** 1.7.2: versão em que o app foi instalado neste PC ("" = instalado antes da 1.7.2). Novidades só daí em diante. */
  versao_instalada?: string
  simulacao: boolean
  credencial_ok: boolean
  encoder: string
  armazenamento: Disco[]
  ocupado_gb_dados: number
  claude: EstadoClaude
  /** DeepFilterNet instalado (limpeza da voz de verdade). */
  limpeza_voz?: boolean
  /** EXTRA: disco onde o app guarda tudo (Regra 0: nunca o C:). Padrão "D:". */
  disco_app?: string
  /** EXTRA: pasta de dados do app, ex. "D:\\CortesApp\\dados". */
  pasta_dados?: string
}

export type TipoTrabalho = 'analise' | 'renderizacao' | 'previa' | 'download' | 'referencia'

export interface Trabalho {
  tipo: TipoTrabalho
  lote?: string
  titulo: string
  progresso: number
  mensagem: string
  atual?: number
  total?: number
  /** Segundos que faltam (estimativa do motor) ou null. */
  eta_s?: number | null
}

export interface Atividade {
  trabalhos: Trabalho[]
  aguardando_revisao: number
  /** EXTRA: total de vídeos prontos (contador "Meus cortes" na barra lateral). */
  n_cortes?: number
}

// ------------------------------------------------------------------ Configuração (cortes_app/config.py)
export type Esforco = 'low' | 'medium' | 'high' | 'xhigh'
export type ModeloWhisper = 'large-v3-turbo' | 'small'

export interface Config {
  /** 1.8.3: postar no Instagram pela API da Meta (guardado, desligado de fábrica) */
  postar_instagram?: boolean
  tem_chave: boolean
  /** 1.7.2: só os 4 últimos caracteres da chave guardada (a chave inteira nunca vem) */
  chave_final?: string
  /** 1.7.2: o Windows não abriu o arquivo protegido das chaves: pedir para colar a chave de novo */
  chave_erro?: string | null
  /** 1.7.2: true = chaves protegidas pelo Windows (DPAPI); false = modo de teste (fora do Windows) */
  chaves_protegidas?: boolean
  /** Como o app usa o Claude: assinatura (Claude Code no PC), chave da API ou sem IA. */
  acesso_claude: AcessoClaude
  /** Só no PUT: vazio = mantém, "-" = apaga. Nunca vem no GET. */
  anthropic_api_key?: string
  modelo_claude: string
  esforco: Esforco
  whisper_modelo: ModeloWhisper
  whisper_threads: number
  /** 1.6.1: modo PC leve (prioridade baixa, metade dos núcleos, uma tarefa por vez) */
  pc_leve?: boolean
  /** 1.6.1: cópia leve 720p só para analisar (rostos, placas, cenas) */
  copia_leve?: boolean
  /** 1.6.1: hora em que a fila da noite começa ("01:00") */
  fila_noite_hora?: string
  /** 1.6.2: placa de vídeo no detector de placas (DirectML) e a sugestão do PC leve (uma vez só) */
  usar_placa_video?: boolean
  pc_leve_sugerido?: '' | 'ligar' | 'agora_nao'
  cortes_por_lote: number
  cortes_longos: number
  duracao_longa_min: number
  horarios: string[]
  nome_canal: string
  arroba: string
  marca_dagua: string
  hashtags: string
  /** Redes em que cada corte é postado (um check por rede). */
  redes_cortes: string[]
  redes_edicao: string[]
  cor_destaque: string
  usar_tela_final: boolean
  desfocar_padrao: boolean
  tirar_pausas: boolean
  pausa_max_cortes: number
  pausa_max_edicao: number
  duracao_edicao_min: number
  duracao_edicao_max: number
  limpar_audio: boolean
  legendas_edicao: boolean
  critico_editorial: boolean
  critico_visual: boolean
  encoder: 'auto' | 'h264_amf' | 'libx264' | string
  fps_saida: 'auto' | '30' | '60' | string
  censura?: Record<string, string>
  /** trocas de palavras nas legendas por canal ("mesmo = memo", uma por linha) */
  jeito_de_falar?: Record<string, string>
  esticar_enfase?: boolean
  /** Limpeza automática: apaga os originais baixados/juntados/enviados N dias depois do lote ficar pronto. */
  limpeza_ativa: boolean
  limpeza_dias: number
  /** onde a aba Baixar mídia salva ("" = pasta do app, com limpeza automática) */
  pasta_downloads?: string
  /** Tema de cores da interface. */
  tema_interface?: 'faixa' | 'painel' | 'grafite' | 'brasa'
  /** Fundo da interface ("windows" = acompanha o claro/escuro do Windows). */
  fundo_interface?: 'escuro' | 'claro' | 'windows'
  /** Teto de gasto com IA por mês, em US$ (0 = sem teto). Ao chegar nele, o app usa o modo Sem IA. */
  limite_mensal_usd?: number
  /** Esconde endereço e nome de passageiro ditos na fala (••• na legenda e sem som). */
  ocultar_dados_pessoais?: boolean
  /** Login do navegador para baixar quando o site pede ("" = nenhum). */
  cookies_navegador?: '' | 'edge' | 'chrome' | 'firefox'
  /** Caminho opcional de um cookies.txt. */
  cookies_arquivo?: string
  // efeitos e música
  sfx_cortes?: boolean
  sfx_edicao?: boolean
  chicote_cortes?: boolean
  transicao_capitulos?: boolean
  jcut_edicao?: boolean
  musica_cortes?: boolean
  musica_edicao?: boolean
  musica_arquivo?: string
  musica_pasta?: string
  /** quantos dB (LU) a música fica abaixo da voz */
  musica_lu_abaixo_voz?: number
  /** Cidade da previsão do tempo e do relógio da tela Hoje (null = nenhuma; não há cidade padrão). */
  cidade_clima?: CidadeClima | null
  /** 1.4.0: palavras que a transcrição costuma errar, por canal ("Comfort, Black, 99"). Lista curta. */
  hotwords?: Record<string, string>
  /** 1.4.0: tema de cada canal para a escolha sem IA ("motorista" | "generico" | "auto"). */
  temas?: Record<string, string>
  /** Canais com a série de cada um (vem também em GET /api/canais). */
  canais?: Canal[]
  /** 1.4.0: chave geral da "Abertura forte" (cold open); cada corte ainda liga a sua. */
  cold_open?: boolean
}

/** 1.7.2: tipo do canal (só define PADRÕES editáveis). games/receitas/fitness: desenho pronto, ainda fora da tela. */
export type TipoCanal = 'vlog' | 'motorista' | 'podcast'
/** O que o tipo mostra na interface. */
export interface RecursosCanal {
  /** privacidade de passageiro e placas, layout motorista/passageiro, pop-ups de corrida, pico de corrida no clima */
  motorista: boolean
  /** layout de duas pessoas recomendado */
  duas_pessoas: boolean
  /** roteiro "Como gravar para o app": "motorista", "vlog" ou "" (sem roteiro: quem só corta vídeo de outra pessoa) */
  gravacao: '' | 'vlog' | 'motorista'
}
export interface LoteCanal {
  cortes: number; longos: number; duracao_longa_min: number; horarios: string[]; reserva: number
  /** 1.7.2: "Mais sugestões por lote" (desligado = cortes + reservas, como sempre) */
  mais_sugestoes?: boolean
  /** total de sugestões com a opção ligada (até 20) */
  sugestoes_total?: number
}
/** Nome e @ que aparecem no vídeo, marca d'água e tela final (1.7.2: de cada canal). */
export interface IdentidadeCanal { nome: string; arroba: string; marca_dagua: string; tela_final: boolean }

/** Canal: cada um tem as próprias regras e referências (as de um nunca valem para outro). */
export interface Canal {
  id: string
  nome: string
  /** 1.7.2 */
  tipo?: TipoCanal
  tipo_nome?: string
  recursos?: RecursosCanal
  lote?: LoteCanal
  identidade?: IdentidadeCanal
  estilo_legenda?: string
  estilo_gancho?: string
  padrao?: boolean
  /** 1.4.0: selo da série do canal ("DIA 12 · META 30K: R$ 8.400"); desligado por padrão. */
  selo_serie?: SeloSerie
  /** hashtags fixas do canal ("#a #b"); sem o campo: ver GET /api/canais/{id}/hashtags */
  hashtags?: string
}

/** Selo da série (canais[i].selo_serie). Marcadores no texto: {n}, {total_curto}, {acumulado}, {pct}, {total}, {falta}. */
export interface SeloSerie {
  ligado: boolean
  /** dia = "Dia N da meta" (N conta desde o começo) · episodio = "Episódio N" · livre = texto livre */
  tipo?: 'dia' | 'episodio' | 'livre'
  texto: string
  n: number
  /** quanto já fez (R$) */
  acumulado: number
  /** meta do ano (R$) */
  valor_total: number
  /** dia em que a série começou (AAAA-MM-DD), para contar o "Dia N" */
  comeco?: string
  /** faturamento por dia ("Quanto você fez hoje?") */
  dias?: Record<string, number>
}
/** 1.7.3: Desafio do canal (canais[i].desafio). Marcadores no texto: {n} {de} {feito} {alvo} {alvo_curto} {falta}
 * {pct} {unidade} (e os antigos {acumulado} {total} {total_curto}). Ver cortes_app/desafio.py. */
export type TipoDesafio = 'dias' | 'episodio' | 'meta' | 'texto'
export interface CicloDesafio {
  nome: string; tipo: TipoDesafio; comeco: string; fim: string; alvo: number; inicial: number; feito: number
  unidade: string; unidade_lado: 'antes' | 'depois'; registro: 'somar' | 'valor_atual'; sentido: 'subir' | 'descer'
  casas: number; dias_total: number; selo_final: string; batida: boolean; fechado_em: number
}
export interface Desafio {
  versao?: number
  ligado: boolean
  tipo: TipoDesafio
  nome: string
  texto: string
  vale_para: 'os_dois' | 'cortes' | 'edicao'
  comeco: string
  total_dias: number
  n: number
  avancar: 'por_lote' | 'manual'
  alvo: number
  inicial: number
  unidade: string
  unidade_lado: 'antes' | 'depois'
  casas: number
  registro: 'somar' | 'valor_atual'
  sentido: 'subir' | 'descer'
  prazo: string
  pergunta: string
  pedir_na_revisao: boolean
  ouvir_no_video: boolean
  feito: number
  dias: Record<string, number>
  dias_em?: Record<string, number>
  ciclos_anteriores: CicloDesafio[]
}
export interface EstadoDesafio {
  data: string; n: number; atual: number; falta: number; pct: number | null; batida: boolean
  fim: string; terminou: boolean; dias_restantes: number | null; valor_do_dia: number | null | undefined
}
export interface DesafioUI extends Desafio {
  estado: EstadoDesafio
  selo_hoje: string
  selo_tamanho: number
  selo_cortado: boolean
  sugestao_novo_ciclo: { comeco: string; prazo: string; alvo: number; inicial: number; nome: string } | null
  canal?: string
  nome_canal?: string
  tipo_canal?: TipoCanal
}
export interface SeloDesafioLote {
  mostrar: boolean; texto: string; congelado: boolean; ep: number | null; tipo: TipoDesafio; data: string | null
  terminou: { fim: string; nome: string } | null
}

export interface ListaCanais {
  canais: Canal[]
  padrao: string
  /** 1.7.2: tipos que a pessoa pode escolher */
  tipos?: { id: TipoCanal; nome: string; descricao: string }[]
}
export type TemaReferencia = 'meta_financeira' | 'vlog_pessoal' | 'carros' | ''

export interface CustoModelo {
  modelo: string
  nome: string
  tokens_entrada: number
  tokens_saida: number
  usd: number
  lotes_com_10_usd: number
}
export interface CustoIA {
  minutos: number
  modelo_atual: string
  /** 1.7.2: quantos cortes o Claude escreve no lote (cortes + reservas + extras) */
  n_cortes?: number
  extras_ia?: number
  modelos: CustoModelo[]
}
export interface UsoIA {
  mes: string
  chamadas: number
  usd_api: number
  usd_assinatura_equivalente: number
  limite_usd: number
}

export interface PreviaLimpeza {
  liberaria_gb: number
  itens: string[]
  ativa: boolean
  dias: number
}

export interface ResultadoLimpeza {
  liberado_gb: number
  itens: string[]
}

export interface Regras {
  texto: string
}

// ------------------------------------------------------------------ Aparência
export interface AparenciaTitulo {
  mostrar: boolean
  fonte: string
  cor: string
  tamanho_pct: number
  largura_max_pct: number
  fundo: { mostrar: boolean; cor: string; opacidade_pct: number }
  espacamento_pct: number
  pos_x_pct: number
  pos_y_pct: number
  /** 1.4.0: estilo do gancho (atual, palavra_destaque, fita, pergunta, contorno_gigante, noticia); "" = o do canal */
  estilo?: string
  /** rótulo vermelho do estilo "notícia" */
  rotulo_noticia?: string
}

/** GET /api/aparencia/opcoes: as listas que o motor conhece agora. */
export interface OpcoesAparencia {
  estilos_legenda: string[]
  estilos_gancho: string[]
  gancho_padrao_canal: Record<string, string>
  /** estilo da legenda que vale quando a pessoa não escolheu (ex.: {danilo: "revelar"}) */
  legenda_padrao_canal?: Record<string, string>
}

export interface AparenciaLegenda {
  fonte: string
  cor: string
  cor_destaque: string
  tamanho_pct: number
  contorno: boolean
  pos_y_pct: number
  max_palavras: number
  /** padrao · caixa · karaoke · pulo · enfase e os que o motor trouxer (GET /api/aparencia/opcoes); "" = o do canal */
  estilo?: string
  /** emoji pequeno em cima da palavra forte */
  emoji?: boolean
}

export interface BarraProgresso {
  mostrar: boolean
  posicao: 'baixo' | 'topo'
  cor: string
  /** só nos cortes de 65 s ou mais (os que monetizam no TikTok) */
  so_longos: boolean
}

export interface Aparencia {
  estilo: string
  titulo: AparenciaTitulo
  legenda: AparenciaLegenda
  identidade: { mostrar: boolean; nome: string; arroba: string; avatar_url: string | null }
  marca_dagua: { mostrar: boolean; texto: string }
  /** 1.6.2 (R4): barra fina que enche durante o vídeo (desligada por padrão; só nos vídeos em pé) */
  barra_progresso?: BarraProgresso
  /** 1.5: logo própria em PNG (desligada por padrão; o arquivo fica em /api/aparencia/logo) */
  logo?: import('./efeitosProntos').LogoAparencia
  /** só no GET: legenda/gancho salvos vazios (seguem o padrão do canal) */
  segue_canal?: SegueCanal
  /** 1.4.1 (P12): de qual canal é este estilo e se o canal tem estilo próprio (senão usa o geral) */
  canal?: string
  estilo_proprio?: boolean
  /** é o canal padrão: o estilo dele é o geral (vale para os canais sem estilo próprio) */
  estilo_geral?: boolean
  memes: {
    /** 1.4.0: padrão do lote para o meme automático da biblioteca (1 por corte, só em pausa) */
    auto?: boolean
    /** 1.4.0: padrão do lote para o comentário na tela sem IA (moldes) */
    comentarios_auto?: boolean
    /** 1.4.0: padrão do lote para a abertura forte (cold open) */
    abertura_forte?: boolean
    emojis: boolean
    /** zoom alternado nos cortes secos */
    zoom: boolean
    popup_dinheiro?: boolean
    zoom_enfase?: boolean
    emoji_animado?: boolean
    /** estilo de todos os pop-ups (dinheiro, km, horas…) */
    estilo_popup?: string
    /** pop-ups também para km, horas e corridas */
    popup_numeros?: boolean
    /** comentários curtos do "narrador" na tela (escritos pelo Claude); padrão ligado */
    comentarios?: boolean
    /** legenda de outra cor quando outra pessoa fala (passageiro); padrão ligado */
    cor_por_voz?: boolean
  }
}

/** GET /api/aparencia: o estilo salvo está vazio ("" = segue o padrão do canal). Só informativo. */
export type SegueCanal = { legenda: boolean; gancho: boolean }

export interface EstiloPronto {
  id: string
  nome: string
  cores: [string, string]
  aparencia: Aparencia
}

// ------------------------------------------------------------------ Lotes
export type Modo = 'cortes' | 'edicao'
export type Formato = 'vertical' | 'horizontal'
export type Etapa =
  | 'na_fila'
  | 'agendado'
  | 'parado'
  | 'baixando'
  | 'transcrevendo'
  | 'escolhendo'
  | 'criticando'
  | 'previas'
  | 'revisao'
  | 'renderizando'
  | 'pronto'
  | 'erro'

export type Qualidade = '1080p' | '720p' | '1440p'
export type Avaliador = 'claude' | 'heuristica'
export type Enquadramento = 'auto' | 'rosto' | 'duplo' | 'cinema'

export interface OpcoesLote {
  /** placas de carro desfocadas desde o 1º quadro (todos os modos; o padrão é do canal) */
  desfocar_placas?: boolean
  quantidade?: number
  duracao_alvo_s?: number
  qualidade?: Qualidade
  avaliador?: Avaliador
  /** EXTRA: acesso escolhido no Estúdio para este lote (avaliador = "heuristica" quando "offline"). */
  acesso_claude?: AcessoClaude
  whisper?: ModeloWhisper
  /** EXTRA: enquadramento padrão escolhido no passo Formato (vale para todos os cortes). */
  modo?: Enquadramento
  /** EXTRA: desfocar passageiros por padrão neste lote. */
  desfocar?: boolean
  /** Os caminhos vêm na ordem escolhida no Estúdio (lista "Vídeos e ordem"). */
  ordem_manual?: boolean
  /** cena encenada / gente conhecida: nomes ditos não levam bipe (endereço, telefone, CPF e placa continuam) */
  cenas_encenadas?: boolean
  /** 1.4.1: "O que você quer neste vídeo?" (só vale com o Claude; até 600 caracteres) */
  pedido?: string
}

export interface LoteResumo {
  id: string
  nome: string
  criado: number
  modo: Modo
  formato: Formato
  etapa: Etapa
  progresso: number
  mensagem: string
  n_sugestoes: number
  n_aprovados: number
  n_prontos: number
  miniatura_url: string | null
  /** Segundos que faltam (estimativa) ou null. */
  eta_s?: number | null
  postar_em?: string | null
  etapa_desde?: number | null
  /** Sugestões extras (reservas) ainda não usadas. */
  n_reservas?: number
  canal?: string
  /** 1.6.1: na fila da noite ("Processar à noite"); null = não está. */
  noite?: import('./fila').NaFila | null
}

export interface NovoLote {
  modo: Modo
  formato: Formato
  nome?: string
  links: string[]
  caminhos: string[]
  referencias: string[] | null
  opcoes: OpcoesLote
  /** Canal do lote: só as regras e referências dele são usadas. */
  canal?: string
  /** 1.6.1: "noite" = entra na fila da noite em vez de começar agora. */
  quando?: 'agora' | 'noite' | 'noite_gerar'
}

export interface Upload {
  caminho: string
  nome: string
  tamanho: number
}

export interface VideoLote {
  id: string
  nome: string
  duracao: number
  vertical: boolean
  url: string
  miniatura_url: string | null
  /** Caminho do vídeo no PC (para levar ao Estúdio com "Juntar outro vídeo"). */
  caminho?: string
  /** 1.4.1 (P7): hora da 1ª imagem ("AAAA-MM-DDTHH:MM:SS", hora local) */
  gravado_em?: string | null
  /** 1.4.1 (H4): marcas HiLight da GoPro (s) */
  hilights?: number[]
  /** 1.6.2: o original estava em HDR (o app converte para a cor normal em todo render) */
  hdr?: boolean
  /** 1.6.3 (opcional; motor antigo não manda): tamanho da imagem do original em pixels, já considerando a rotação.
   *  Usado no aviso "vídeo pesado para este PC" (fonte 4K na Edição completa). */
  largura?: number
  altura?: number
}

export interface Trecho {
  video: string
  inicio: number
  fim: number
  capitulo?: string
}

export interface Critica {
  veredito: 'aprovar' | 'ajustar' | 'rejeitar'
  nota: number
  problemas: string[]
}

export type EstadoPrevia = 'pronta' | 'gerando' | 'erro' | null

export interface Corte {
  id: string
  /** 1.5: efeitos prontos e animações do app neste corte (tempos do vídeo pronto; ver docs/API.md) */
  extras?: import('./efeitosProntos').ExtraCorte[]
  /** 1.5: música deste corte (ausente = a do lote) */
  musica?: EscolhaMusicaCorte
  aprovado: boolean
  titulo_gancho: string
  ganchos_alternativos: string[]
  descricao: string
  motivo: string
  forca: number
  nota_gancho: number
  nota_arco: number
  nota_emocao: number
  nota_autonomia: number
  longo: boolean
  horario: string
  modo: Enquadramento
  desfocar: boolean
  tirar_pausas: boolean
  formato: Formato
  trechos: Trecho[]
  duracao: number
  duracao_estimada: number
  etiquetas: string[]
  critica: Critica | null
  previa_url: string | null
  previa_estado: EstadoPrevia
  /** Sugestão extra: fica fora dos horários até ser usada no lugar de outro corte. */
  reserva?: boolean
  /** Marcado como longo, mas abaixo do mínimo de conteúdo (64 s). */
  alerta_longo?: boolean
  /** Emojis de reação: momento no vídeo original e nome do emoji (ex.: "risada"). */
  emojis?: { video: string; tempo: number; emoji: string }[]
  /** O vídeo deste corte não saiu na última geração: motivo em português simples. Sem `erro_render_mantido`, o
   *  corte fica sem arquivo; com ele, o vídeo de antes continua valendo. */
  erro_render?: string
  /** 1.6.3: a nova tentativa falhou, mas o vídeo de antes continua (arquivo, duração e relatório inalterados). */
  erro_render_mantido?: boolean
  /** 1.6.3: quando a nova tentativa falhou (timestamp em segundos). */
  erro_render_em?: number
  /** 1.6.3: a prévia deste corte travou (o FFmpeg parou ou ficou lento demais) neste PC: a montagem pode travar também. */
  previa_travou?: boolean
  /** 1.6.3: a prévia completa não saiu (o app mostrou uma prévia simples): o motivo técnico. */
  previa_falha?: string

  // ---------------------------------------------------------------- 1.4.0 (plano.versao 2); ausentes em lotes antigos
  /** o que o vídeo esconde (bipe, ••• na legenda, palavra fora da legenda) */
  ocultar?: ItemOcultar[]
  /** o que a pessoa liberou na revisão ("Tirar bipe", "Mostrar"); o motor não esconde de novo */
  ocultar_liberado?: { video: string; inicio: number; acao: AcaoOcultar; texto?: string }[]
  /** sugestão de abertura forte (cold open) */
  abrir_com?: AbrirCom | null
  abrir_com_ligado?: boolean
  /** espelho de abrir_com_ligado (nome que o render lê) */
  cold_open?: boolean
  /** selos de horário (arco do dia) */
  selos?: SeloHorario[]
  selos_ligado?: boolean
  aviso_selos?: string
  arco_do_dia?: boolean
  /** o que a poda automática tirou de dentro do corte */
  podas?: Poda[]
  /** partes que a pessoa devolveu (a tela mostra com "Tirar de novo") */
  podas_devolvidas?: Poda[]
  trechos_antes_da_poda?: Trecho[]
  /** a pessoa confirmou que quem aparece autorizou (sugestão com exige_consentimento) */
  consentimento_confirmado?: boolean
  sugerido_por?: 'claude' | 'heuristica'
  tipo_historia?: string
  fala_chave?: string
  fala_chave_ok?: boolean | 'aproximada' | 'fora_do_trecho' | null
  /** dois cortes que contam a mesma história em vídeos seguidos ("Parte 1/2") */
  parte?: { n: number; de: number; grupo?: string }
  /** 1.4.1 (P6): a "pergunta do resultado" ("chuta quanto eu fiz"), agendada antes da revelação */
  pergunta_resultado?: boolean
  /** 1.4.1 (P2): ajustes dos pop-ups de R$ feitos na revisão */
  dinheiro_ajustes?: AjusteDinheiro[]
  /** a pessoa já abriu e conferiu os pop-ups de R$ deste corte (o selo deixa de pedir "conferir") */
  dinheiro_conferido?: boolean
  /** fala da vida privada de outra pessoa (salário, aluguel…): só com autorização dela */
  exige_consentimento?: boolean
  /** 1.4.1 (H4): o criador marcou este momento (HiLight da GoPro ou "marca essa" falado); hora = relógio da gravação */
  marcado_pelo_criador?: { tempo: number; hora?: string | null; tipo?: 'hilight' | 'falado' }
  avisos?: string[]
  ajustes_inicio?: string[]
  /** veio de "Mais sugestões" */
  sugestao?: boolean
  /** id da sugestão de onde este corte veio ("S3") */
  veio_de?: string
  /** meme automático e comentário na tela, por corte (sem o campo: o padrão do Estilo dos vídeos) */
  memes_auto?: boolean
  comentarios_auto?: boolean
  /** como o vídeo foi feito (só depois de gerar) */
  relatorio_render?: RelatorioRender
  /** o que entrou de fato no vídeo gerado */
  efeitos_usados?: EfeitosUsados
}

export type AcaoOcultar = 'bipar' | 'mascarar' | 'sem_legenda'
export interface ItemOcultar {
  video: string
  inicio: number
  fim: number
  /** endereço, telefone, cpf, placa, cep, nome · baixa_confianca · gps, oracao, cortesia */
  motivo: string
  acao: AcaoOcultar
  texto: string
  prob?: number
}
export interface AbrirCom {
  video: string
  inicio: number
  fim: number
  texto: string
  /** em que segundo do corte a frase aparece */
  t_no_corte: number
  motivo?: string
}
export interface SeloHorario {
  t: number
  trecho: number
  video: string
  inicio: number
  texto: string
  papel: 'setup' | 'meio' | 'payoff'
}
export interface Poda {
  video: string
  inicio: number
  fim: number
  motivo: 'retake' | 'repeticao' | 'gagueira' | 'promessa' | 'muleta' | string
  texto: string
}
export interface RelatorioRender {
  /** "Feito com a placa de vídeo (AMD) · 4 min" */
  linha?: string
  /** ex.: "A prévia sai sem o desfoque; o vídeo final sai com desfoque" */
  aviso_previa?: string
  avisos?: string[]
  encoder?: string
  placa?: boolean
  queda?: string | null
  segundos?: number
  lufs?: number | null
  previa?: boolean
  /** 1.6.3: feito no modo seguro (sem memes e efeitos) */
  seguro?: boolean
}
export interface EfeitosUsados {
  /** [t, nome, tipo, duração] */
  meme?: [number, string, string, number] | null
  comentario_auto?: string | null
  cold_open?: [number, number] | null
  ocultos?: [number, number][]
  duvidosas?: [number, number][]
}

export interface PlanoCortes {
  modo: 'cortes'
  cortes: Corte[]
  /** 1.5: música do lote (ausente = como nas Configurações) */
  musica?: EscolhaMusicaLote
  /** 2 = 1.4.0 (campos novos nos cortes) */
  versao?: number
  /** "Mais sugestões": outras boas ideias fora do lote (id S1, S2…) */
  sugestoes?: Corte[]
  /** conferência do relógio da câmera com as horas ditas na fala; `aviso` quando a correção ficou desligada */
  horas_camera?: { confiavel: boolean; ajuste_min: number; n_horas_faladas: number; aviso?: string }
  /** 1.4.1: pedido da dona para este lote e o "Não deu para…" do Claude */
  pedido?: string
  aviso_pedido?: string | null
}

export interface Edicao {
  id: string
  /** 1.6.1: só a versão curta não saiu ("Gerar versão curta"); a longa está pronta. 1.6.3: se já havia uma versão
   *  curta (`arquivo_curto`, que aparece em Prontos com versao "curta"), ela continua valendo. */
  erro_curta?: string
  /** 1.5: música deste vídeo (ausente = a do lote) */
  musica?: EscolhaMusicaCorte
  titulos: string[]
  titulo: string
  descricao: string
  formato: Formato
  legendas: boolean
  tirar_pausas: boolean
  desfocar: boolean
  /** placas deste vídeo (sem o campo: a escolha do lote e, sem ela, a do canal) */
  placas_auto?: boolean
  modo: Enquadramento
  trechos: Trecho[]
  /** 1.8.1: cartão e plim no valor falado, no "Só juntar os vídeos" (desligado de fábrica) */
  cartoes?: boolean
  /** tipo do vídeo (rota própria: PUT /narracao); ausente = conversa */
  tipo_video?: string
  duracao: number
  duracao_estimada: number
  previa_url: string | null
  previa_estado: EstadoPrevia
  momento_thumbnail: { video: string; inicio: number; fim: number } | null
  /** O vídeo não saiu na última geração: motivo em português simples. */
  erro_render?: string
  /** 1.6.3: a nova tentativa falhou, mas o vídeo de antes continua (arquivo, duração, relatório e curta inalterados). */
  erro_render_mantido?: boolean
  /** 1.6.3: quando a nova tentativa falhou (timestamp em segundos). */
  erro_render_em?: number
  /** 1.6.3: a prévia travou neste PC (a montagem pode travar também). */
  previa_travou?: boolean
  /** 1.6.3: a prévia completa não saiu (o app mostrou uma prévia simples): o motivo técnico. */
  previa_falha?: string
  /** como o vídeo foi feito (só depois de gerar) */
  relatorio_render?: RelatorioRender
}

export interface PlanoEdicao {
  modo: 'edicao'
  edicao: Edicao
  /** 1.5: música do lote (ausente = como nas Configurações) */
  musica?: EscolhaMusicaLote
  /** 1.4.1: pedido da dona para este lote e o "Não deu para…" do Claude */
  pedido?: string
  aviso_pedido?: string | null
}

export type Plano = PlanoCortes | PlanoEdicao

// 1.5.0 — música escolhida na revisão (ver cortes_app/musica_yt.py e api/musica.ts)
/** config = como nas Configurações › Edição; faixa = uma da biblioteca de Música (id yt_… ou lv_…). */
export interface EscolhaMusicaLote {
  modo: 'config' | 'nenhuma' | 'faixa'
  faixa?: string
  /** "Cortar no ritmo": trocas de cena, pop-ups e zoom na batida mais perto (±120 ms). Desligado por padrão. */
  ritmo?: boolean
  /** música por baixo da voz: baixo 22 LU, médio 18 LU (padrão), alto 14 LU abaixo da fala */
  volume?: 'baixo' | 'medio' | 'alto'
  /** 1.6.1 (M1): ajuste fino por cima do nível, em % (-50 a +100; 0 = sem ajuste). "+30%" = 2,3 dB a mais */
  ajuste?: number
}
/** lote = segue a música do lote. */
export interface EscolhaMusicaCorte {
  modo: 'lote' | 'nenhuma' | 'faixa'
  faixa?: string
}

export interface QualidadePronto {
  tecnico: string[]
  visual: { nota: number | null; aprovado: boolean; problemas: string[] } | null
}

export interface Pronto {
  /** 1.6.2: aprovado sozinho pela fila "Analisar e gerar à noite" (selo "confira antes de postar") */
  aprovado_pelo_app?: boolean
  item_id: string
  arquivo: string
  url: string
  duracao: number
  titulo: string
  horario: string
  descricao: string
  hashtags: string
  legenda_completa: string
  qualidade: QualidadePronto
  postado: boolean
  /** Um check por rede (config.redes_cortes / redes_edicao). postado = todas marcadas. */
  postado_em?: Record<string, boolean>
  /** "Não vou postar": sai da fila de postagem. */
  descartado?: boolean
  /** EXTRA: miniatura do vídeo pronto (poster do player). */
  miniatura_url?: string | null
  /** 1.4.1 (H1): comentário para fixar (o editado ou o sugerido) */
  comentario_fixar?: string
  comentario_editado?: boolean
  /** 1.4.1 (H2): resultado anotado ~2 dias depois */
  resultado_post?: ResultadoPost | null
  /** 1.6.1 "Os dois": "longa" (…_youtube.mp4) ou "curta" (…_reels.mp4); mesmo item_id */
  versao?: 'longa' | 'curta'
  /** 1.6.1: formato deste arquivo (a versão curta de um 16:9 sai em pé). Ausente = o do lote */
  formato?: Formato
}

/** 1.4.1 (H2) */
export interface ResultadoPost {
  views: number | null
  curtidas: number | null
  comentarios: number | null
  compartilhamentos: number | null
  anotado_em: number
  redes?: string[]
}

/** 1.4.1 (P2): "Corrigir"/"Tirar" um pop-up de R$ (tempo do vídeo original) */
export interface AjusteDinheiro {
  video: string
  tempo: number
  acao: 'tirar' | 'corrigir'
  texto?: string
  ouvido?: string
}

export interface Lote {
  id: string
  nome: string
  criado: number
  modo: Modo
  formato: Formato
  etapa: Etapa
  /** 1.6.1: na fila da noite; null = não está. */
  noite?: import('./fila').NaFila | null
  progresso: number
  mensagem: string
  erro: string | null
  log_final: string | null
  videos: VideoLote[]
  /** Quantos vídeos entraram no lote (vale também antes de eles serem preparados, quando `videos` ainda vem vazio). */
  n_videos?: number
  /** 1.6.3: quantos links o lote tem para baixar (0 = só arquivos do PC; ausente no motor antigo). */
  n_links?: number
  plano: Plano | null
  prontos: Pronto[]
  /** EXTRA: opções usadas na criação (rodapé "Vertical 1080p", duração alvo). */
  opcoes?: OpcoesLote
  eta_s?: number | null
  /** Quem escolheu os momentos de fato. */
  avaliador?: Avaliador
  /** Aviso para a usuária (ex.: limite do Claude atingido, usado o modo sem IA). */
  aviso?: string | null
  /** A limpeza automática já apagou os vídeos originais: não dá mais para renderizar nem gerar prévias. */
  originais_apagados?: boolean
  /** Os vídeos vieram de um cartão de memória e já foram copiados para o disco do app. */
  copiado_do_cartao?: boolean | number
  /** Dia em que os vídeos vão ao ar ("AAAA-MM-DD"). */
  postar_em?: string | null
  /** Quando começou a fase atual (análise ou geração), em segundos epoch. */
  etapa_desde?: number | null
  canal?: string
  /** série ligada e o dia gravado sem faturamento: a revisão pergunta ("Quanto o Danilo fez em 13/12?") */
  serie_faturamento_pendente?: { data: string; canal: string; pergunta: string; unidade?: string; unidade_lado?: 'antes' | 'depois'; casas?: number } | null
  /** 1.7.3: o selo do desafio deste lote (mesmo cálculo do render) */
  selo_desafio?: SeloDesafioLote | null
  /** selo da série congelado neste lote (calculado pelo dia da gravação) */
  selo_serie?: { texto: string; data: string; fixado_em: number; ep?: number; editado?: boolean } | null
  /** 1.6.3: a geração atual (ou a última) foi pedida no modo seguro (processador, sem memes e efeitos) */
  modo_seguro?: boolean
}

export interface LinhaDoTempo {
  duracao: number
  barras: number[]
  reacoes: [number, number][]
  fala: [number, number][]
}

export interface Transcricao {
  segmentos: { ini: number; fim: number; texto: string }[]
}

// ------------------------------------------------------------------ Biblioteca
export interface CorteBiblioteca {
  /** 1.6.2: aprovado sozinho pela fila "Analisar e gerar à noite" */
  aprovado_pelo_app?: boolean
  lote: string
  item_id: string
  titulo: string
  url: string
  miniatura_url: string | null
  duracao: number
  formato: Formato
  criado: number
  horario: string
  postado: boolean
  postado_em?: Record<string, boolean>
  descartado?: boolean
  /** Dia do lote, "YYYY-MM-DD". */
  dia?: string
  descricao: string
  hashtags: string
  legenda_completa: string
  nota_visual: number | null
  /** EXTRA: modo do lote de origem (para o selo Corte/Edição e o filtro sem nova requisição). */
  modo?: Modo
  /** EXTRA: nome do lote de origem (mostrado no cartão). */
  lote_nome?: string
  /** Quem escolheu o texto ("heuristica" = sem IA). */
  avaliador?: Avaliador | null
  /** 1.4.1: canal do lote, comentário para fixar (H1) e resultado do post (H2) */
  canal?: string
  comentario_fixar?: string
  comentario_editado?: boolean
  resultado_post?: ResultadoPost | null
  /** 1.6.1 "Os dois": "longa" (…_youtube.mp4) ou "curta" (…_reels.mp4, até 2:59); mesmo item_id. Ausente = vídeo único. */
  versao?: 'longa' | 'curta'
}

export interface EdicaoBiblioteca {
  /** 1.6.1: "curta" = a versão curta de "os dois" (só para descartado) */
  versao?: 'curta'
  postado?: boolean
  /** Parcial: só as redes enviadas mudam. */
  postado_em?: Record<string, boolean>
  descartado?: boolean
  descricao?: string
  hashtags?: string
  titulo?: string
}

// ------------------------------------------------------------------ Downloads
export type Plataforma = 'youtube' | 'tiktok' | 'instagram' | 'twitch' | 'kick' | 'facebook' | 'drive' | 'outro'

export type FormatoBaixar = 'mp4' | 'mp3' | 'm4a' | 'wav'
/** O que o link tem (POST /api/downloads/consultar); opcoes vazias = não deu para saber */
export interface ConsultaLink { titulo: string | null; duracao: number | null; opcoes: { qualidade: string; /** o nome que o site usa (1920x804 é "1080p") */ nome?: string; tamanho: number | null; h264?: boolean }[]
  /** por que não veio nenhuma */
  motivo?: 'login' | 'login_recusado' | 'indisponivel' | 'playlist' | 'sem_info' | null }

export interface NovoDownload {
  url: string
  /** 1.7.9: mp3, m4a e wav = só o som (a qualidade do vídeo não vale) */
  formato?: FormatoBaixar
  /** "1080p", "576p"…: o menor lado do vídeo; "melhor" = até 4K */
  qualidade: string
  depois: 'nada' | 'criar_lote'
  modo?: Modo
  /** pasta onde salvar ("" = pasta do app, que entra na limpeza automática) */
  pasta?: string
  /** tentar de novo: não troca a pasta lembrada */
  de_novo?: boolean
}

export interface Download {
  id: string
  url: string
  plataforma: Plataforma
  titulo: string
  progresso: number
  velocidade: string | null
  eta: string | null
  estado: 'na_fila' | 'baixando' | 'pronto' | 'erro'
  erro: string | null
  arquivo: string | null
  duracao: number | null
  miniatura_url: string | null
  criado: number
  formato?: FormatoBaixar
  /** 1.8.3: o site pediu login: entrar nesta conta e tentar de novo */
  pede_login?: 'youtube' | 'instagram' | null
  pedido?: Pick<NovoDownload, 'qualidade' | 'depois' | 'modo'>
  pasta?: string | null
  /** veio só som (MP3 ou narração do Drive) */
  audio?: boolean
  /** EXTRA: lote criado automaticamente quando depois = "criar_lote". */
  lote?: string | null
  /** Pasta do Drive: bytes já baixados / total e arquivos prontos / total. */
  bytes_baixados?: number
  bytes_total?: number
  arquivos_prontos?: number
  arquivos_total?: number
  /** Pronto: todos os arquivos que vieram do link (uma pasta do Drive traz vários) e o tamanho somado em bytes. */
  arquivos?: string[]
  tamanho?: number
}

/** Um vídeo de uma pasta do PC (GET /api/pasta_videos), para escolher quais entram e em que ordem. */
export interface VideoPasta {
  caminho: string
  nome: string
  /** bytes */
  tamanho: number
  /** segundos; null quando não deu para ler */
  duracao: number | null
  miniatura_url: string | null
  /** 1.6.3: o vídeo já é em pé (celular em pé; considera a rotação). Ausente no motor antigo: o Estúdio tenta pela miniatura. */
  vertical?: boolean
  /** 1.7.7: hora local da gravação (ISO, sem fuso); null quando o arquivo não diz */
  gravado_em?: string | null
}

// ------------------------------------------------------------------ Referências
export interface VideoReferencia {
  titulo: string
  url?: string
  duracao_total_s: number | null
  cortes_por_minuto: number | null
  palavras_por_minuto: number | null
}

export interface Referencia {
  id: string
  nome: string
  links: string[]
  /** Canal dono desta referência. */
  canal?: string
  tema?: TemaReferencia
  /** Guia feito só com títulos e durações (instalado pronto); "Analisar de novo" completa no PC. */
  analise_leve?: boolean
  observacao?: string
  ativa: boolean
  guia: string
  resumo: string
  videos: VideoReferencia[]
  status: { etapa: string; mensagem: string; erro: string | null; atual?: number; total?: number; posicao_fila?: number | null }
  /** vídeos que o app baixou e assistiu na última análise / quantos tentou */
  assistidos?: number
  tentados?: number
  /** guia feito assistindo aos vídeos (4 ou mais, ou todos os que havia) */
  completo?: boolean
  /** na análise só com títulos: quantos títulos foram lidos */
  titulos_lidos?: number
  analisado?: number
  /** sites que recusaram o download (ex.: Instagram pedindo login) */
  bloqueados?: { site: string; motivo: string }[]
  guia_editado?: boolean
  guia_anterior?: { texto: string; quando: number } | null
}

// ------------------------------------------------------------------ Atualização do app
export interface Atualizacao {
  atual: string
  disponivel: string | null
  ha_nova: boolean
  novidades?: string[]
  data?: string | null
  /** resultado da última atualização feita (mostrado uma vez depois de reabrir) */
  ultima?: { de: string; para: string; ok: boolean; erro: string; quando: number } | null
  erro: string | null
  /** chave de leitura do GitHub guardada neste PC (o valor nunca vem) */
  tem_chave?: boolean
  /** true = funcionando; false = o GitHub recusou; null = não deu para testar agora */
  chave_ok?: boolean | null
  chave_vence_em_dias?: number | null
  /** 1.7.2: conferência da assinatura (Ed25519) da versão nova; null = não há versão nova */
  assinatura?: { estado: 'ok' | 'ausente' | 'invalida' | 'desligada' | 'sem_rede'; chave: string | null; motivo: string } | null
  /** versão nova que apareceu mas NÃO passou na conferência (não é oferecida) */
  bloqueada?: string | null
}

// ------------------------------------------------------------------ Novidades (sininho)
export interface Evento {
  quando: number
  tipo: 'etapa' | 'download' | string
  titulo: string
  texto: string
  lote: string
  nivel: 'info' | 'ok' | 'erro'
}

// ------------------------------------------------------------------ Biblioteca de memes
export type EtiquetaMeme = 'risada' | 'choque' | 'vergonha' | 'fail' | 'vitoria' | 'suspense' | 'dinheiro' | 'confusao' | 'raiva' | 'tchau'
export type StatusMeme = 'a_conferir' | 'aprovado' | 'fora'
export type TipoMeme = 'som' | 'video' | 'imagem'

export interface Meme {
  id: string
  nome: string
  titulo: string
  url: string | null
  tipo: TipoMeme
  tags: EtiquetaMeme[]
  /** trecho do original (s) */
  inicio: number
  fim: number
  duracao_original: number | null
  visualizacoes: number | null
  em_alta: boolean
  classico: boolean
  status: StatusMeme
  /** adicionado pela pessoa (por link ou enviado do PC) */
  proprio: boolean
  origem: 'lista' | 'link' | 'arquivo'
  baixado: boolean
  /** duração do arquivo pronto (s) */
  duracao: number | null
  arquivo_url: string | null
  /** arquivo enviado do PC, para a prévia do "Ajustar trecho" */
  original_url: string | null
  baixado_em: number | null
  erro: string | null
  baixando: 'fila' | 'baixando' | null
  /** o link da lista saiu do ar e o app achou outro parecido */
  trocado: boolean
  url_original: string | null
}

export interface FilaMemes {
  ativa: boolean
  atual: string | null
  pendentes: number
  total: number
  feitos: number
  erros: number
}

export interface BibliotecaMemes {
  memes: Meme[]
  fila: FilaMemes
  etiquetas: EtiquetaMeme[]
  pasta: string
}

export interface NovoMemeLink {
  url: string
  nome: string
  tipo: 'som' | 'video'
  tags: EtiquetaMeme[]
  inicio?: number
  fim?: number
}

export interface EdicaoMeme {
  status?: StatusMeme
  inicio?: number
  fim?: number
  tags?: EtiquetaMeme[]
  nome?: string
}

// ------------------------------------------------------------------ previsão do tempo (tela Hoje, Open-Meteo)
/** Cidade escolhida em Configurações › Canal (e cada sugestão da busca). */
export interface CidadeClima {
  nome: string
  /** estado (ou região, fora do Brasil): há cidades com o mesmo nome */
  admin1: string
  latitude: number
  longitude: number
  /** fuso IANA (ex.: America/Sao_Paulo); vazio se o serviço não mandou */
  timezone: string
  /** só nas sugestões da busca */
  pais?: string
  pais_codigo?: string
}

/** Nome de ícone que a tela troca por um ícone lucide. */
export type IconeClima = 'sol' | 'lua' | 'sol-nuvem' | 'lua-nuvem' | 'nuvem' | 'neblina' | 'garoa' | 'chuva' | 'chuva-forte' | 'neve' | 'trovoada' | 'granizo'

export interface HoraClima {
  /** YYYY-MM-DD no fuso da cidade */
  data: string
  dia: 'hoje' | 'amanha'
  hora: number
  temperatura: number | null
  /** chance de chuva (%) */
  chance: number | null
  /** chuva prevista na hora (mm) */
  mm: number | null
  codigo: number | null
  icone: IconeClima
}

export interface DiaClima {
  data: string
  /** "Dom", "Seg"… */
  dia_semana: string
  max: number | null
  min: number | null
  chance: number | null
  mm: number | null
  codigo: number | null
  icone: IconeClima
  descricao: string
}

export interface Clima {
  /** null = nenhuma cidade escolhida (a tela convida a escolher) */
  cidade: { nome: string; admin1: string } | null
  timezone: string
  /** segundos em relação ao UTC (ex.: -10800) */
  utc_offset: number
  /** quando a previsão foi baixada (epoch s) */
  atualizado_em: number | null
  /** sem internet: é a última previsão guardada */
  desatualizado: boolean
  atual: { temperatura: number; codigo: number | null; descricao: string; icone: IconeClima; mm: number | null; de_dia: boolean } | null
  horas: HoraClima[]
  dias: DiaClima[]
  fonte?: string
}
