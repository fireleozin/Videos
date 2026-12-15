// Editor do corte (1.6.0): tipos das camadas de efeito, do desfoque à mão, das vistas da GoPro e de "Meus trechos".
// Os campos novos do Corte entram por "module augmentation" (este arquivo), sem mexer no types.ts dos outros.
export {}

export type TipoEfeito = 'velocidade' | 'replay' | 'congelar' | 'zoom' | 'tremor' | 'transicao' | 'pronto'
export type Intensidade = 'leve' | 'media' | 'forte'
export type EstiloTransicao = 'flash' | 'preto' | 'zoom' | 'desfoque' | 'glitch'

/** Uma camada de efeito. Tempos do VÍDEO DE ORIGEM (como os trechos): o render converte pelo corte das pausas. */
export interface EdicaoEfeito {
  id: string
  tipo: TipoEfeito
  video: string
  inicio: number
  /** fim (para congelar/zoom/tremor/pronto é o início + a duração; na transição é igual ao início) */
  fim: number
  /** desligado = continua guardado, mas não entra no vídeo */
  ligado?: boolean
  /** velocidade 0,5–2 (câmera lenta / acelerado); replay 0,5–1 */
  velocidade?: number
  intensidade?: Intensidade
  /** transição: estilo e o trecho (índice ≥ 1) em que ela entra */
  estilo?: EstiloTransicao
  trecho?: number
  /** efeito pronto ou animação do app */
  efeito?: string
  nome?: string
  origem?: 'pronto' | 'animacao'
  /** animação "R$ subindo": o valor */
  valor?: number
  /** efeito pronto/animação no vídeo todo, do 1º ao último quadro (ex.: moldura REC) */
  inteiro?: boolean
  /** congelar: aproxima 6% devagar (padrão ligado) */
  zoom_lento?: boolean
}

export type MotivoDesfoque = 'tela_app' | 'placa' | 'rosto' | 'outro'
/** Retângulo borrado (fração do quadro do vídeo de origem). Sem início/fim = o corte todo. */
export interface AreaDesfoque {
  id: string
  video: string
  x: number
  y: number
  w: number
  h: number
  inicio?: number | null
  fim?: number | null
  motivo: MotivoDesfoque
  ligado?: boolean
}

export interface PlacaAchada {
  video: string
  inicio: number
  fim: number
  /** instante com a melhor detecção (para mostrar o quadro) */
  t: number
  x: number
  y: number
  w: number
  h: number
  nota: number
  n: number
}

/** A procura de placas de um corte (roda em segundo plano). */
export interface ProcuraPlacas {
  estado: 'procurando' | 'pronto' | 'erro' | null
  progresso: number
  placas: PlacaAchada[]
  segundos_lidos: number
  detector: string | null
  erro: string | null
}

export interface Onda {
  ini: number
  fim: number
  duracao_video: number
  barras: number[]
  palavras: [number, number, string][]
}

export interface EfeitoPronto {
  id: string
  nome: string
  tipo: 'som' | 'overlay' | 'transicao' | 'elemento' | 'animacao'
  modo: string
  duracao: number | null
  baixado: boolean
  etiquetas: string[]
  origem: 'pronto' | 'animacao'
}

export interface VistaGoPro { video: string; tempo: number; x: number; y: number; w: number; h: number }
export type NomeVista = 'estrada' | 'interior'
export interface VistasLote {
  vistas: Partial<Record<NomeVista, VistaGoPro>>
  videos_horizontais: string[]
  /** 1.4.1: as vistas vieram do último lote do mesmo canal e da mesma câmera */
  origem?: { de: 'ultima_vez'; camera?: string } | null
}

/** Detector de placas melhor (opcional, AGPL-3.0, baixado à parte). */
export interface EstadoPlacasIA {
  instalado: 'n' | 's' | null
  ligado: boolean
  licenca: string
  aviso: string
  padrao: 'n' | 's'
  variantes: { id: 'n' | 's'; nome: string; mb: number }[]
  ms_por_quadro: number | null
  segundos_por_minuto: number | null
  baixando: boolean
  progresso: number
  erro: string | null
}

export interface RespostaMeusTrechos { id: string; duracao_estimada: number; avisos: string[]; horario: string }

/** O que o render aplicou de fato (efeitos_usados.edicoes, tempos do vídeo final). */
export interface EdicaoAplicada { id?: string; tipo: TipoEfeito; t: number; dur?: number; estilo?: string; som?: boolean }

declare module './types' {
  interface Corte {
    /** 1.6: camadas de efeito do editor (não destrutivas) */
    edicoes?: EdicaoEfeito[]
    /** 1.6: áreas borradas à mão (tela do app, placa, rosto sem autorização) */
    desfoques?: AreaDesfoque[]
    /** 1.6 (P14): procurar placas e borrar sozinho (sem o campo: o padrão do app, desligado) */
    placas_auto?: boolean
    /** placas achadas que a pessoa disse "não é placa" */
    placas_ignoradas?: { video: string; x: number; y: number; w: number; h: number; t?: number }[]
    /** lembrete "passageiro autorizou?" respondido */
    passageiro_autorizou?: boolean
    /** feito à mão em "Meus trechos" */
    manual?: boolean
    /** os trechos como estavam antes do primeiro ajuste (quando o motor não guardou sugestao_original) */
    trechos_originais?: Trecho[]
    /** como o corte saiu da análise (escrito só pelo motor): "Voltar ao original" usa os trechos daqui */
    sugestao_original?: { titulo_gancho?: string; forca?: number; trechos?: Trecho[]; aprovado?: boolean; reserva?: boolean }
  }
  interface Config {
    /** 1.6 (P14): procurar e borrar placas por padrão nos cortes (cada corte pode mudar) */
    desfocar_placas?: boolean
    /** usar o detector de placas melhor quando ele estiver baixado */
    placas_ia?: boolean
  }
  interface EfeitosUsados {
    /** 1.6: o que o editor pôs no vídeo (tempo do vídeo final) */
    edicoes?: EdicaoAplicada[]
  }
}
