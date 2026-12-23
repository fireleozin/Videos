// Narração gravada à parte e tipo do vídeo da edição completa (1.4.1). Contrato em docs/API.md
// ("Narração e tipo do vídeo"). No modo de demonstração (?mock=1) responde com dados de exemplo.
import { MOCK, pedir } from './client'

/** conversa, vlog e juntar usam o áudio do próprio vídeo; os outros três, a narração por cima */
export type TipoVideo = 'conversa' | 'vlog' | 'juntar' | 'montado' | 'bruto' | 'hibrido'
export const TIPOS_NARRACAO: TipoVideo[] = ['montado', 'bruto', 'hibrido']

export interface SugestaoTipo {
  tipo: TipoVideo
  nome: string
  motivo: string
  duracao_videos?: number
  duracao_narracao?: number | null
  /** 1.6.1: "curto" quando é "já montado" de até 6 min (sugere Reels/TikTok/Shorts) */
  destino_sugerido?: 'youtube' | 'curto'
}

export interface ArquivoNarracao { caminho: string; nome: string; duracao: number | null }

export interface AncoraNarracao {
  id: string
  /** tempo na narração (s) */
  n: number
  /** tempo na linha do tempo dos vídeos (s) */
  v: number
  /** empurrão da pessoa (s): a cena entra mais cedo (-) ou mais tarde (+) em relação à fala */
  ajuste: number
  ativa: boolean
  /** achada pelo app (false = posta à mão) */
  auto: boolean
  nota: number | null
  /** trecho da narração e da fala do vídeo que casaram */
  fala: string
  cena: string
  video: string
  v_local: number
  /** quanto a cena ficou fora do lugar depois do limite de velocidade (s; perto de 0 = encaixou) */
  erro: number | null
}

/** Fala que cita algo que aparece na tela (99, calculadora, Mercedes…): escolher a cena com um clique. */
export interface CandidatoVisual {
  id: string
  n: number
  palavra: string
  fala: string
  v_estimado: number
  /** quadros em volta de onde a fala cai hoje (rel = segundos antes/depois) */
  opcoes: { v: number; video: string; v_local: number; rel: number }[]
}

export interface ResumoNarracao {
  duracao?: number
  vel_min?: number
  vel_max?: number
  segmentos?: number
  avisos: string[]
  sem_fala_s?: number
  fala_camera_s?: number
  narracao_s?: number
}

export interface EstadoNarracao {
  ativo: boolean
  edicao?: boolean
  tipo: TipoVideo
  nome_tipo?: string
  nomes: Record<TipoVideo, string>
  sugestao?: { tipo: TipoVideo; motivo: string } | null
  tem_narracao?: boolean
  arquivo_nome?: string | null
  desloc?: number
  volume_original_db?: number
  abafar?: boolean
  legenda_narracao?: boolean
  esticar?: boolean
  estender?: boolean
  bipe_palavrao?: boolean
  encurtar_silencios?: boolean
  abaixar_fala_antiga?: boolean
  /** 1.8.1: cartão "R$ 300" e plim quando a fala diz um valor */
  cartoes?: boolean
  placas?: boolean
  /** 1.6.2: com música de fundo, o som original desce mais ~4 dB (desligado por padrão) */
  original_mais_baixo?: boolean
  candidatos_visuais?: CandidatoVisual[]
  limites?: { volume_min: number; volume_max: number; desloc_max: number; ajuste_max: number; vel_min: number; vel_max: number }
  ancoras: AncoraNarracao[]
  resumo?: ResumoNarracao | null
  duracao_narracao?: number
  duracao_video?: number
}

export interface MudancaNarracao {
  tipo?: TipoVideo
  desloc?: number
  volume_original_db?: number
  original_mais_baixo?: boolean
  abafar?: boolean
  legenda_narracao?: boolean
  esticar?: boolean
  estender?: boolean
  ancoras?: { id: string; ajuste?: number; ativa?: boolean }[]
  nova_ancora?: { n: number; v: number }
  apagar_ancora?: string
  bipe_palavrao?: boolean
  encurtar_silencios?: boolean
  abaixar_fala_antiga?: boolean
  /** 1.8.1: cartão "R$ 300" e plim quando a fala diz um valor */
  cartoes?: boolean
  placas?: boolean
  dispensar_visual?: number
}

export const NOMES_TIPO: Record<TipoVideo, string> = {
  conversa: 'Conversa',
  vlog: 'Vlog (fala + cenas curtas)',
  juntar: 'Só juntar os vídeos',
  montado: 'Vídeo já montado (só narração e legenda)',
  bruto: 'Gravação bruta + narração',
  hibrido: 'Misto (fala na câmera + narração nos vãos)',
}

export const TEXTO_TIPO: Record<TipoVideo, string> = {
  conversa: 'Só as falas, sem as pausas. Para conversa, desabafo e quem fala para a câmera.',
  vlog: 'As falas e, entre elas, cenas curtas sem fala (2 a 4 s) com imagem boa. Imagem parada, escura ou repetida fica de fora.',
  juntar: 'Todos os vídeos inteiros, um depois do outro, na ordem da lista e com o som deles. Nada é cortado.',
  montado: 'O vídeo já vem editado. Nada é cortado: o app só encaixa a narração nas cenas (acelera ou desacelera um pouco) e põe a legenda.',
  bruto: 'Gravação crua. Para cada frase da narração, o app escolhe o pedaço da gravação na ordem certa, pulando imagem ruim.',
  hibrido: 'Você fala na câmera e narra por cima nos vãos. Sua fala na câmera fica inteira e a narração entra só onde não tem fala.',
}

// ------------------------------------------------------------------ demonstração
let mockEstado: EstadoNarracao = {
  ativo: true, edicao: true, tipo: 'montado', nomes: NOMES_TIPO, tem_narracao: true, arquivo_nome: 'narracao.m4a',
  sugestao: { tipo: 'montado', motivo: 'Parece um vídeo já montado: tem narração separada e pouca fala no vídeo.' },
  desloc: 0, volume_original_db: -8, abafar: true, legenda_narracao: true, esticar: false, estender: false,
  bipe_palavrao: true, encurtar_silencios: true, abaixar_fala_antiga: true, placas: true, cartoes: true,
  candidatos_visuais: [
    { id: 'C1', n: 103.2, palavra: '99', fala: 'e agora na 99 tá', v_estimado: 101.4,
      opcoes: [-6, -4, -2, 0, 2, 4, 6].map((d) => ({ v: 101.4 + d, video: 'V1', v_local: 101.4 + d, rel: d })) },
  ],
  limites: { volume_min: -24, volume_max: 0, desloc_max: 30, ajuste_max: 15, vel_min: 0.85, vel_max: 1.25 },
  duracao_narracao: 252.5, duracao_video: 239.5,
  ancoras: [
    { id: 'A1', n: 165.9, v: 158.4, ajuste: 0, ativa: true, auto: true, nota: 4.2, fala: 'e aí, será que ia chover ou não', cena: 'E será que vai chover, hein?', video: 'V1', v_local: 158.4, erro: 0.1 },
    { id: 'A2', n: 178.7, v: 168.5, ajuste: 0, ativa: true, auto: true, nota: 2.9, fala: 'depois assiste um videozinho', cena: 'Um videozinho, hein?', video: 'V1', v_local: 168.5, erro: 0.0 },
    { id: 'A3', n: 210.4, v: 203.8, ajuste: 0, ativa: true, auto: true, nota: 3.1, fala: '86km soldado em 5 horas', cena: 'Rodamos 86km, 5h', video: 'V1', v_local: 203.8, erro: -0.2 },
  ],
  resumo: { duracao: 249.1, vel_min: 0.9, vel_max: 1.25, segmentos: 7, avisos: [], sem_fala_s: 249.1, narracao_s: 247.5 },
}

async function mock<T>(metodo: string, caminho: string, corpo?: unknown): Promise<T> {
  await new Promise((r) => setTimeout(r, 250))
  if (caminho.startsWith('/api/narracao/sugerir')) {
    const temNarr = !!(corpo as { narracao?: string })?.narracao
    return (temNarr
      ? { tipo: 'montado', nome: NOMES_TIPO.montado, motivo: 'Parece um vídeo já montado: a narração tem quase a mesma duração do vídeo.', duracao_videos: 239.5, duracao_narracao: 252.5, destino_sugerido: 'curto' }
      : { tipo: 'conversa', nome: NOMES_TIPO.conversa, motivo: 'Padrão (o app ainda não ouviu estes vídeos). Dá para trocar na revisão.', duracao_videos: 1800 }) as T
  }
  if (caminho.startsWith('/api/narracao/escolher_arquivo') || caminho.startsWith('/api/narracao/arquivo')) {
    return { caminho: 'D:\\Videos\\Danilo\\narracao.m4a', nome: 'narracao.m4a', duracao: 252.5 } as T
  }
  if (caminho.startsWith('/api/narracao/audios_baixados')) {
    return [{ caminho: 'D:\\CortesApp\\dados\\downloads\\narracao.m4a', nome: 'narracao.m4a', duracao: 252.5 }] as T
  }
  if (metodo === 'PUT') {
    const m = (corpo ?? {}) as MudancaNarracao
    mockEstado = { ...mockEstado, ...m, ancoras: mockEstado.ancoras.map((a) => ({ ...a, ...(m.ancoras?.find((x) => x.id === a.id) ?? {}) })) }
    delete (mockEstado as Partial<MudancaNarracao>).nova_ancora
  }
  // como o motor: as placas da narração vêm da escolha feita no Estúdio para o lote
  const lote = metodo === 'GET' ? /^\/api\/lotes\/([^/]+)\/narracao$/.exec(caminho)?.[1] : undefined
  const escolha = lote ? (await pedir<{ opcoes?: { desfocar_placas?: boolean } }>('GET', `/api/lotes/${lote}`).catch(() => null))?.opcoes?.desfocar_placas : undefined
  return JSON.parse(JSON.stringify({ ...mockEstado, placas: escolha ?? mockEstado.placas })) as T
}

function chamar<T>(metodo: string, caminho: string, corpo?: unknown): Promise<T> {
  if (MOCK) return mock<T>(metodo, caminho, corpo)
  return pedir<T>(metodo, caminho, corpo)
}

export const apiNarracao = {
  ver: (lote: string) => chamar<EstadoNarracao>('GET', `/api/lotes/${encodeURIComponent(lote)}/narracao`),
  ajustar: (lote: string, m: MudancaNarracao) => chamar<EstadoNarracao>('PUT', `/api/lotes/${encodeURIComponent(lote)}/narracao`, m),
  sugerir: (caminhos: string[], narracao?: string | null) => chamar<SugestaoTipo>('POST', '/api/narracao/sugerir', { caminhos, narracao: narracao || undefined }),
  escolherArquivo: () => chamar<Partial<ArquivoNarracao>>('POST', '/api/narracao/escolher_arquivo'),
  conferirArquivo: (caminho: string) => chamar<ArquivoNarracao>('GET', `/api/narracao/arquivo?caminho=${encodeURIComponent(caminho)}`),
  audiosBaixados: () => chamar<ArquivoNarracao[]>('GET', '/api/narracao/audios_baixados'),
}
