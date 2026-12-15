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
}

export interface ItemFila {
  lote: string
  nome: string
  etapa: EtapaFila
  posicao: number
  n_itens: number
}

export interface EstadoFila {
  hora: string
  comeca: string
  na_janela: boolean
  itens: ItemFila[]
  rodando: string | null
  pc_leve: boolean
  pc_leve_ocupado: boolean
}

const VAZIA: EstadoFila = { hora: '01:00', comeca: 'hoje à 01:00', na_janela: false, itens: [], rodando: null, pc_leve: false, pc_leve_ocupado: false }

const id = (l: string) => encodeURIComponent(l)

export const apiFila = {
  ver: () => (MOCK ? Promise.resolve(VAZIA) : pedirAoApp<EstadoFila>('GET', '/api/fila')),
  agendar: (lote: string, etapa: EtapaFila, itens?: string[]) =>
    (MOCK ? Promise.resolve(VAZIA) : pedirAoApp<EstadoFila>('POST', `/api/fila/${id(lote)}`, { etapa, itens: itens ?? [] })),
  agora: (lote: string) => (MOCK ? Promise.resolve({ ok: true }) : pedirAoApp<{ ok: boolean }>('POST', `/api/fila/${id(lote)}/agora`)),
  tirar: (lote: string) => (MOCK ? Promise.resolve({ ok: true }) : pedirAoApp<{ ok: boolean }>('DELETE', `/api/fila/${id(lote)}`)),
}

export const rotuloEtapaFila = (e: EtapaFila) => (e === 'renderizar' ? 'gerar os vídeos' : 'analisar os vídeos')
