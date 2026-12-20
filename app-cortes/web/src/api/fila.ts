// Fila da noite e modo PC leve (1.6.1, L3 e L4). Contrato em docs/API.md ("Fila da noite").
// No modo de demonstração (?mock=1) responde com uma fila vazia.
import { MOCK, pedirAoApp } from './client'

export type EtapaFila = 'analisar' | 'renderizar'

export interface NaFila {
  etapa: EtapaFila
  hora: string
  /** "hoje à 01:00", "amanhã às 23:00"… */
  comeca: string
  posicao: number
  /** 1.6.2: "Analisar e gerar à noite" */
  gerar_depois?: boolean
}

/** 1.6.2: "O que a noite fez" (tela Hoje) */
export interface LoteDaNoite {
  lote: string
  nome: string
  /** gerou | so_analisou | erro */
  etapa?: 'gerou' | 'so_analisou' | 'erro'
  feitos?: number
  /** `mantido`: 1.6.3, a nova tentativa falhou mas o vídeo de antes continua pronto (não é falha de verdade) */
  falhas?: { id: string; titulo: string; motivo: string; mantido?: boolean }[]
  conferir?: { id: string; titulo: string; motivo: string }[]
  erro?: string
}

export interface ItemFila {
  lote: string
  nome: string
  etapa: EtapaFila
  posicao: number
  n_itens: number
  gerar_depois?: boolean
}

export interface EstadoFila {
  hora: string
  comeca: string
  na_janela: boolean
  itens: ItemFila[]
  rodando: string | null
  /** lotes que não geraram à noite (bloqueio que apareceu depois de entrar na fila); somem com "Entendi" */
  avisos?: { lote: string; nome: string; texto: string; quando: number }[]
  pc_leve: boolean
  pc_leve_ocupado: boolean
  /** 1.6.2 */
  relatorio?: { quando: number; lotes: LoteDaNoite[] } | null
  /** 1.6.2: o app ficou fechado (ou o PC reiniciou) na hora da fila e ela não terminou */
  retomar?: { desde: number; lotes: string[]; /** aberto pelo Windows na hora da fila: continua sozinho nesta hora */ auto_em?: number } | null
  /** 1.6.2: "Continuar agora" ligado (a fila roda fora da hora) */
  agora?: boolean
}

const VAZIA: EstadoFila = { hora: '01:00', comeca: 'hoje à 01:00', na_janela: false, itens: [], rodando: null, pc_leve: false, pc_leve_ocupado: false }

const id = (l: string) => encodeURIComponent(l)

/** ?mock=1&cenario=travou (1.6.3): "O que a noite fez" com uma falha de verdade e um vídeo de antes mantido. */
function vaziaMock(): EstadoFila {
  try {
    if (new URLSearchParams(window.location.search).get('cenario') !== 'travou') return VAZIA
  } catch { return VAZIA }
  return {
    ...VAZIA,
    relatorio: {
      quando: Date.now() / 1000 - 4 * 3600,
      lotes: [{
        lote: '2026-12-20_011500_travou_cortes', nome: 'Sáb 19/12 · 4 cortes', etapa: 'gerou', feitos: 2,
        falhas: [
          { id: 'C3', titulo: 'A corrida mais curta da minha vida: 200 metros', motivo: 'a montagem do vídeo travou' },
          { id: 'C1', titulo: 'Ela jurou que eu era o ex dela 😳', motivo: 'a montagem do vídeo travou', mantido: true },
        ],
      }],
    },
  }
}

export const apiFila = {
  ver: () => (MOCK ? Promise.resolve(vaziaMock()) : pedirAoApp<EstadoFila>('GET', '/api/fila')),
  agendar: (lote: string, etapa: EtapaFila, itens?: string[], gerar_depois?: boolean) =>
    (MOCK ? Promise.resolve(VAZIA) : pedirAoApp<EstadoFila>('POST', `/api/fila/${id(lote)}`, { etapa, itens: itens ?? [], ...(gerar_depois ? { gerar_depois: true } : {}) })),
  retomar: (quando: 'agora' | 'noite') => (MOCK ? Promise.resolve(VAZIA) : pedirAoApp<EstadoFila>('POST', '/api/fila/retomar', { quando })),
  fecharRelatorio: () => (MOCK ? Promise.resolve({ ok: true }) : pedirAoApp<{ ok: boolean }>('DELETE', '/api/fila/relatorio')),
  agora: (lote: string) => (MOCK ? Promise.resolve({ ok: true, esperando: false }) : pedirAoApp<{ ok: boolean; esperando?: boolean }>('POST', `/api/fila/${id(lote)}/agora`)),
  conferir: (lote: string, itens?: string[], so_fortes?: boolean) =>
    (MOCK ? Promise.resolve({ bloqueios: [], avisos: [] }) : pedirAoApp<{ bloqueios: string[]; avisos: string[] }>('POST', `/api/fila/${id(lote)}/conferir`, { itens: itens ?? [], so_fortes: !!so_fortes })),
  fecharAviso: (lote: string) => (MOCK ? Promise.resolve({ ok: true }) : pedirAoApp<{ ok: boolean }>('DELETE', `/api/fila/avisos/${id(lote)}`)),
  tirar: (lote: string) => (MOCK ? Promise.resolve({ ok: true }) : pedirAoApp<{ ok: boolean }>('DELETE', `/api/fila/${id(lote)}`)),
}

export const rotuloEtapaFila = (e: EtapaFila, gerarDepois?: boolean) =>
  (e === 'renderizar' ? 'gerar os vídeos' : gerarDepois ? 'analisar e gerar os vídeos' : 'analisar os vídeos')
