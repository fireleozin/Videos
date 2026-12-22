// Tipos do Destaq Cut, iguais aos do contrato (docs/destaq_cut/CONTRATO.md, seções 3 a 9). Os nomes dos campos são os do
// servidor: não trocar aqui sem trocar lá.

export type Formato = 'vertical' | 'horizontal'
export type FaixaItem = 'texto' | 'efeito' | 'midia'
export type TipoEfeitoCut = 'zoom' | 'tremor' | 'congelar' | 'velocidade' | 'replay' | 'transicao' | 'raiva' | 'continua'
export type TipoItem = 'texto' | 'midia' | TipoEfeitoCut
export type QuemFez = 'chat' | 'ia' | 'mao' | 'sugestao'
export type OrigemMidia = 'meme' | 'som' | 'pronto' | 'animacao' | 'emoji' | 'arquivo'
export type TipoMidia = 'video' | 'imagem' | 'som'
export type JeitoPausa = 'manter' | 'acelerar' | 'cortar'
export type EstiloTexto = 'contorno' | 'dinheiro' | 'tarja'
export type AnimacaoTexto = 'pop' | 'aparecer' | 'nenhuma'
export type Intensidade = 'suave' | 'leve' | 'media' | 'forte'

export interface VideoProj {
  id: string; nome: string; dur: number; fps: number; w: number; h: number; tem_audio: boolean
  gravado_em?: string | null; sumiu?: boolean
}
export interface Trecho {
  id: string; video: string; inicio: number; fim: number
  /** pedaço repetido: 1, 2… (sem o campo = o original) */
  copia?: number
  /** a pessoa dividiu aqui: não se junta sozinho ao de antes */
  dividido?: boolean
}
/** centro do item em % do quadro (0 a 100) quando `modo` é "livre"; `larg_pct` só em mídia */
/** no "auto", x_pct, y_pct e larg_pct são o lugar que o app achou: a prévia usa esses números */
export interface Pos { modo: 'alta' | 'media' | 'baixa' | 'livre' | 'auto'; x_pct?: number; y_pct?: number; larg_pct?: number }

export type Ancora =
  | { em: 'fala'; texto: string; ocorrencia?: number | 'todas' }
  | { em: 'tempo'; t: number }
  | { em: 'agulha' } | { em: 'inicio' } | { em: 'fim' } | { em: 'selecao' }
  | { em: 'item'; id: string; borda: 'inicio' | 'fim' }
  | { em: 'origem'; video: string; s: number }

/** Um item do projeto. Os campos de cada tipo são opcionais aqui: a tela lê o que o tipo usa. Tempos em segundos do vídeo de origem. */
export interface Item {
  id: string; faixa: FaixaItem; tipo: TipoItem; video: string; inicio: number; fim: number
  ligado: boolean; por: QuemFez; pedido?: number | null; grupo?: string | null; ancora?: Ancora | null
  /** em qual pedaço o item aparece, quando o vídeo tem pedaço repetido ("-" = o pedaço dele foi cortado); na transição, o
   *  pedaço que começa nela */
  trecho?: string | null
  /** número do pedaço repetido em que foi posto (sem o campo = o original) */
  copia?: number
  /** do começo ao fim do vídeo pronto: `video`, `inicio` e `fim` ficam só de referência */
  inteiro?: boolean
  /** nasceu da divisão deste outro item */
  parte_de?: string; avos?: string[]
  /** a sugestão explica por que foi posta */
  motivo?: string
  // texto
  texto?: string; estilo?: EstiloTexto | string; pos?: Pos; tamanho?: number; cor?: string | null; animacao?: AnimacaoTexto
  // efeitos
  /** zoom mirado: ponto para onde ele cresce, em % do quadro do projeto (sem os campos, 50 e 40) */
  x_pct?: number; y_pct?: number
  intensidade?: Intensidade; fica?: boolean; velocidade?: number; /** replay: quantas vezes repete (1 a 4; sem o campo, 1) */ vezes?: number; rampa?: boolean; acrescenta?: boolean; zoom_lento?: boolean
  // mídia
  origem?: OrigemMidia; ref?: string; nome?: string; midia?: TipoMidia; comeco?: number; volume_db?: number; mudo?: boolean
  borda?: boolean; params?: Record<string, unknown>; estado?: 'pronto' | 'esperando' | 'erro'
  /** ajuste de fábrica do arquivo, em dB, sem o `volume_db` da pessoa (que soma). null = ainda não medido */
  ganho_db?: number | null
  /** narração gravada à parte: presa à posição `linha` (segundos no MONTADO), por `dur` segundos, e não a uma cena */
  /** (vem do servidor) como a imagem se mistura com o vídeo e se ela ocupa o quadro inteiro (fogo, fumaça…) */
  modo?: ModoMidia | null; tela_cheia?: boolean
  papel?: 'narracao'; linha?: number | null; dur?: number; abaixar_original_db?: number
}

/** `lumakey` se mostra como `screen`; `colorkey`, só em "Ver este momento" */
export type ModoMidia = 'cartao' | 'alfa' | 'screen' | 'multiply' | 'lumakey' | 'colorkey' | (string & {})
export interface Risco { id: string; video: string; inicio: number; fim: number; texto: string; ligado: boolean
  /** onde o corte acontece de verdade: no ponto mais quieto perto da palavra (o app grava logo depois) */
  emenda?: [number, number] | null; parte_de?: string; avos?: string[] }
export interface RegraPausas {
  jeito: JeitoPausa; velocidade: number; minimo_s: number
  excecoes: { id?: string; video: string; inicio: number; fim: number; jeito: JeitoPausa; parte_de?: string; avos?: string[] }[]
}
export interface Volume { id: string; video: string; inicio: number; fim: number; ganho_db: number; parte_de?: string; avos?: string[] }
export interface MusicaProj {
  id: string; faixa: string; nome: string; comeco: number
  volume: 'baixo' | 'medio' | 'alto'; ajuste: number; ligado: boolean
  /** do começo ao fim do vídeo pronto: aí `video`, `inicio` e `fim` não existem */
  inteiro?: boolean
  video?: string; inicio?: number; fim?: number
  /** termina em outro vídeo: `fim` é o segundo dele */
  video_fim?: string
  /** quanto a prévia toca nas pausas da fala, em dB, já com volume e ajuste (vem do servidor); com alguém falando, 8 dB a menos */
  ganho_previa?: number
}
export interface TrocaLegenda { id: string; video?: string; inicio?: number; fim?: number; de: string; para: string; todas: boolean }
export interface EsconderLegenda { id?: string; video: string; inicio: number; fim: number; parte_de?: string; avos?: string[] }
/** x, y, w, h: fração de 0 a 1 do quadro de origem */
export interface Desfoque { id: string; video: string; inicio: number; fim: number; x: number; y: number; w: number; h: number; motivo: string
  /** anda com o alvo marcado no instante `s` (segundo da origem) */
  s?: number; segue?: boolean
  /** seguindo: o app ainda procura o caminho, a caixa está parada; perdeu: em `fim` o alvo sumiu, a pessoa marca de novo dali */
  estado?: 'seguindo' | 'pronto' | 'perdeu'
  /** (vem do servidor) todo lugar em que o borrão acaba e o vídeo continua. Só `previa/alvo.ts` lê */
  paradas?: ParadaBorrao[]
  /** (vem do servidor) [s da origem, x, y, w, h], em fração do quadro do PROJETO: é o que a prévia desenha */
  quadros?: QuadroDesfoque[] }
/** `s` da origem. troca: a câmera mudou; limite: o app só procura 30 s para cada lado */
export interface ParadaBorrao { s: number; motivo: 'perdeu' | 'saiu' | 'troca' | 'limite' }
export type QuadroDesfoque = [s: number, x: number, y: number, w: number, h: number]
export type PlacaIgnorada = Pick<Desfoque, 'id' | 'video' | 'inicio' | 'fim' | 'x' | 'y' | 'w' | 'h'>
/** "não é dado pessoal": esta fala sai sem bipe */
export interface DadoIgnorado { id: string; video: string; inicio: number; fim: number }
export type ChaveRegra =
  | 'legenda.ligada' | 'legenda.tamanho' | 'legenda.altura' | 'legenda.cor' | 'legenda.cor_destaque' | 'legenda.estilo'
  | 'legenda.caixa_alta' | 'legenda.fundo' | 'legenda.palavras_por_vez' | 'legenda.dinheiro' | 'legenda.hora' | 'legenda.numeros'
export interface Regra { id: string; chave: ChaveRegra | string; valor: unknown; frase?: string; nos_cortes?: boolean | null
  /** vale também nos projetos novos deste canal */
  sempre?: boolean }

export interface Pedido {
  n: number; uid?: string; quando: string; por: QuemFez; frase: string; resumo: string
  estado: 'aplicado' | 'esperando' | 'pendente' | 'desfeito'; ligado: boolean; alvos: string[]
  /** para onde ir ao tocar no pedido (num corte, onde ele começa) */
  ponto?: { video: string; s: number } | null
  /** só ligou ou desligou algo à mão: não vale uma linha na lista (o Ctrl+Z desfaz) */
  oculto?: boolean
  /** o servidor não manda estes dois para a tela */
  ops?: Op[]; inversas?: Op[]
  /** (também só por dentro) em que ordem entrou no vídeo, quando esperou uma resposta */
  vez?: number
  motivo?: string; grupo?: string | null
}

export type ModoEnquadramento = 'auto' | 'rosto' | 'duplo' | 'cinema' | 'livre'
/** Enquadramento só de `inicio` a `fim` (origem). No "livre", x_pct e y_pct são o centro do recorte em % da FILMAGEM e `escala`
 *  vai de 1 (o maior recorte que cabe) a 4. As partes de um vídeo nunca se sobrepõem */
export interface ParteEnquadro { id: string; video: string; inicio: number; fim: number; modo: ModoEnquadramento; x_pct?: number; y_pct?: number; escala?: number; parte_de?: string; avos?: string[] }
/** `modo` vale onde não há parte; sem ele = "auto" */
export interface EnquadroVideo { modo?: ModoEnquadramento; partes?: ParteEnquadro[] }
export interface Projeto {
  versao: number; rev: number
  /** quadros por segundo do vídeo pronto (30 ou 60; vem do servidor) */
  fps?: number
  id: string; nome: string; canal: string; formato: Formato
  /** próximo id de cada letra: só o servidor (e o exemplo) tem */
  prox?: Record<string, number>
  /** id provisório da tela → id de verdade (também só por dentro) */
  tmps?: Record<string, string>
  videos: VideoProj[]; trechos: Trecho[]; itens: Item[]; riscos: Risco[]; pausas: RegraPausas; volumes: Volume[]
  musicas: MusicaProj[]; legenda: { trocas: TrocaLegenda[]; esconder: EsconderLegenda[] }
  desfoques: Desfoque[]; placas_ignoradas: PlacaIgnorada[]; dados_ignorados?: DadoIgnorado[]; enquadramento: Record<string, EnquadroVideo>
  regras: Regra[]; pedidos: Pedido[]; pendencias: { id: string; n: number; resposta: RespostaChat }[]
  rev_gerada: number | null
  /** pedidos que o Refazer do topo ainda devolve, do mais antigo ao último (uma mudança nova esvazia) */
  refazer?: number[]
}

/** Uma mudança do projeto (seção 6 do contrato). A tabela de campos é do servidor; aqui só o nome é fixo. */
export type NomeOp =
  | 'texto.inserir' | 'texto.mudar' | 'efeito.inserir' | 'efeito.mudar' | 'midia.inserir' | 'midia.mudar'
  | 'item.mover' | 'item.ligar' | 'item.apagar' | 'item.copiar'
  | 'video.inserir' | 'trecho.cortar' | 'trecho.devolver' | 'trecho.dividir' | 'trecho.aparar' | 'trecho.mover' | 'trecho.copiar'
  | 'fala.riscar' | 'fala.devolver' | 'pausas.definir' | 'pausa.mudar' | 'volume.definir'
  | 'musica.inserir' | 'musica.mudar' | 'musica.apagar' | 'legenda.trocar' | 'legenda.esconder'
  | 'regra.definir' | 'regra.apagar' | 'desfoque.inserir' | 'desfoque.mudar' | 'desfoque.apagar' | 'placa.ignorar' | 'placa.voltar' | 'dado.ignorar' | 'dado.voltar'
  | 'enquadramento.definir' | 'formato.definir' | 'projeto.renomear'
export interface Op { op: NomeOp; [campo: string]: unknown }

// ------------------------------------------------------------------ resposta do chat (seção 7)
export type TipoResposta =
  | 'aplicado' | 'confirmar' | 'escolher' | 'completar' | 'esperando' | 'baixar' | 'nao_achei' | 'nao_sei' | 'nao_da'
  | 'protegido' | 'info' | 'controle' | 'varios'
export interface OpcaoChat {
  id: string; rotulo?: string; ops?: Op[]; video?: string; inicio?: number; fim?: number; final?: number
  antes?: string; achado?: string; depois?: string; url?: string; midia?: TipoMidia
  /** opção de cor: "#RRGGBB", para mostrar a amostra */
  cor?: string
}
/** desfazer e refazer: `n` = aquele pedido; `quantos` = os últimos tantos; `agora` = o app já fez, a tela não mostra o botão */
export interface BotaoChat { id: string; rotulo?: string; n?: number; quantos?: number; agora?: boolean }
export interface RespostaChat {
  tipo: TipoResposta; resumo: string; ops?: Op[]; ir_para?: { video: string; s: number } | null
  /** em `nao_sei` e `nao_achei`: até 3 caminhos prontos, com `ops`. "Não era isso" num `confirmar` traz um `nao_sei` destes no
   *  mesmo cartão, com `guardado` (a frase de antes) e o botão da IA. Sem `pendencia`, a tela manda as `ops` ela mesma */
  opcoes?: OpcaoChat[]; todas?: boolean; pergunta?: string; guardado?: PedidoGuardado | null; botoes?: BotaoChat[]
  /** resposta da IA: uma frase por mudança e o que a pessoa precisa saber. A tela mostra TODAS antes de "Aplicar" */
  linhas?: string[]; avisos?: string[]
  regra?: { chave: string; pergunta_cortes?: boolean } | null; partes?: RespostaChat[]
  /** `n` do pedido que esta resposta criou (para o [Desfazer] do cartão) */
  pedido?: number | null
  /** numa parte de `varios`: a pendência desta parte (a da resposta inteira vem fora dela) */
  pendencia?: string | null
}
/** O que a pessoa pediu e onde ela estava: serve para retomar o pedido quando a fala chega ou quando ela completa a frase. */
export interface PedidoGuardado { frase: string; agulha: { video: string; s: number } | null; selecionado: string | null; ultimo?: string | null }

// ------------------------------------------------------------------ rotas (seção 9)
export interface ResumoProjeto {
  /** para "começar igual ao último" oferecer só projeto do mesmo canal (proposta; sem ele, só quando há um canal) */
  canal?: string
  id: string; nome: string; quando: string; dur: number; miniatura: string | null
  estado: 'editando' | 'preparando' | 'fila' | 'gerando' | 'pronto' | 'erro' | string; pronto: boolean
  /** 0 a 1, enquanto prepara ou gera (opcional) */
  progresso?: number
}
/** Projeto na lixeira. `dias` = quantos faltam para sumir de vez */
export interface ProjetoApagado { id: string; nome: string; apagado_em: string; dias: number }
/** Pedaço de ~60 s da base. Refeito ("Não é placa"), ganha outra `url`; a antiga abre por mais alguns minutos. */
export interface ParteBase { de: number; ate: number; url: string }
export interface PreparoVideo {
  /** vídeo que ainda está chegando (id "N…") */
  nome?: string; progresso?: number | null
  /** segundos até a prévia ficar pronta; null = ainda não dá para saber */
  falta_s?: number | null
  arquivo: 'ok' | 'sumiu' | 'fazendo' | 'erro'
  onda?: 'ok' | 'fazendo' | 'erro'
  fala: { estado: 'ok' | 'fazendo' | 'sem_fala' | 'erro' | 'fila'; ate_s?: number }
  placas?: { estado: 'ok' | 'fazendo' | 'erro' | 'fila' | 'desligada'; ate_s?: number }
  /** a base vem SÓ em `partes`; `url` fica null. "ok" = as partes cobrem o vídeo inteiro */
  base: { estado: 'ok' | 'fazendo' | 'erro' | 'fila'; partes?: ParteBase[]; url: string | null; ate_s?: number; erro?: string }
  original?: { url: string | null }
  som?: { url: string | null }
  tira?: TiraMiniaturas | null
}
export type Preparo = Record<string, PreparoVideo>
/** `n` miniaturas de w × h em linhas de `colunas` (sem o campo = todas numa linha só) */
export interface TiraMiniaturas { url: string; passo_s: number; w: number; h: number; n: number; colunas?: number }
export interface Protecao { id: 'placa' | 'bipe' | 'dados' | string; ligada: boolean }
export interface EstadoRender { estado: 'parado' | 'fila' | 'gerando' | 'pronto' | 'erro'; progresso?: number; eta_s?: number | null; mensagem?: string; rev?: number | null }
/** antes de apertar Gerar: null = ainda não dá para saber quanto leva */
export interface PrevisaoGerar { previsao_s: number | null; aprendido: boolean; avisos: string[] }
export interface EstadoJanela { geracao: number; estado: 'fazendo' | 'pronta' | 'erro'; progresso?: number; url?: string | null; de?: number; ate?: number; mensagem?: string }
/** A conta do tempo feita pelo servidor para este `projeto` (null ou ausente: vale a da tela). Usar: montarEdl(projeto, { fala, tempo }) */
export interface ComTempo { tempo?: Tempo | null }
export interface AbrirProjeto extends ComTempo { projeto: Projeto; preparo: Preparo; protecoes: Protecao[]; ia: { pode: boolean; modelo?: string }; previa_original?: boolean }
export interface EstadoProjeto extends ComVolta { rev: number; projeto: Projeto | null; preparo: Preparo; render: EstadoRender | null; janela: EstadoJanela | null }
export interface OpRecusada { i: number; motivo: string }
export interface OpAviso { i: number; texto: string }
/** `voltar_em_s`: o app ainda vai terminar algo sozinho (emenda, volume, lugar do meme, borrão seguindo). Perguntar /estado
 *  depois disso, e de novo enquanto ele vier: sumiu = acabou */
export interface ComVolta extends ComTempo { voltar_em_s?: number | null }
export interface RespostaOps extends ComVolta { rev: number; projeto: Projeto; pedido: Pedido | null; recusadas: OpRecusada[]; avisos?: OpAviso[] }
export interface RespostaPedido extends ComVolta { rev: number; projeto: Projeto; resposta: RespostaChat; pendencia: string | null }

/** [início, fim, "palavra", certeza] em segundos do vídeo de origem */
export type Palavra = [number, number, string, number]
export interface FraseFala { ini: number; fim: number; palavras: Palavra[] }
export interface FalaVideo { estado: 'ok' | 'ouvindo' | 'sem_fala' | 'erro'; ate_s: number; frases: FraseFala[]; pausas: { inicio: number; fim: number }[]
  /** o que sai com bipe por ser dado pessoal ou palavrão */
  protegidas?: { inicio: number; fim: number; motivo: string }[] }
export type Fala = Record<string, FalaVideo>

export interface OpcaoAcervo { origem: OrigemMidia; ref: string; nome: string; midia: TipoMidia; dur?: number; url?: string; ganho_db?: number | null; miniatura?: string }
export interface BuscaAcervo { q: string; etiqueta?: string; opcoes: OpcaoAcervo[]; para_baixar: OpcaoAcervo[]; reserva: OpcaoAcervo[]; enviar?: boolean }
export interface EstimativaIA { usd: number; usd_max?: number; texto?: string; modelo?: string; envio?: string; aviso?: string | null }
export interface PedidoIA { id: string; estado: 'fazendo' | 'pronto' | 'erro' | 'cancelado'; resposta?: RespostaChat; pendencia?: string | null; mensagem?: string }
/** Recebimento pelo celular: a pessoa lê o QR e manda os vídeos. */
export interface CelularAberto { id: string; url: string; /** imagem pronta (data:image/…) */ qr: string; /** segundos */ expira_em: number }
export interface ArquivoCelular { nome: string; tamanho: number; recebido: number; /** null até chegar inteiro */ caminho: string | null; erro: string | null; gravado_em?: string | null }
/** `parado` = o código foi fechado ou venceu; `conectado` = a página está aberta no celular agora */
export interface EstadoCelular { estado: 'esperando' | 'recebendo' | 'parado'; arquivos: ArquivoCelular[]; aberto?: boolean; conectado?: boolean; expira_em?: number }
/** POST /api/escolher_videos: o que a pessoa marcou na janela do Windows (nada é copiado). Os três últimos são opcionais. */
export interface ArquivoEscolhido { caminho: string; nome: string; tamanho: number; gravado_em?: string | null; dur?: number | null; vertical?: boolean; miniatura_url?: string | null }
export interface NovoProjeto { arquivos: string[]; links: string[]; nome: string; formato: Formato; canal: string
  /** "começar igual ao último": id do projeto que serve de modelo */
  como?: string }
/** `seguro`: só o processador, em blocos menores (quando a geração trava) */
export interface CorpoGerar { qualidade: string | null; a_noite: boolean; seguro?: boolean }

// ------------------------------------------------------------------ tempo (seção 3)
export interface PecaMontagem { trecho: string; video: string; ini: number; fim: number; em: number; parado?: number }
export interface Passada { de: number; ate: number; vel: number; em: number }
export interface Tempo { fps: number; montagem: PecaMontagem[]; passadas: Passada[]; total_montado: number; total_final: number
  /** muda quando muda qualquer coisa que entra na conta, inclusive a fala que chegou */
  marca?: string }
