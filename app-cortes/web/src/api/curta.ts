// Destino da edição completa e versão curta até 2:59 (1.6.1, D1). Contrato em docs/API.md ("Destino e versão curta").
// No modo de demonstração (?mock=1) responde com dados de exemplo.
import { MOCK, pedir } from './client'

export type Destino = 'youtube' | 'curto' | 'os_dois'

export const DESTINOS: { valor: Destino; rotulo: string; ajuda: string }[] = [
  { valor: 'youtube', rotulo: 'YouTube (vídeo longo)', ajuda: 'Sem limite de duração.' },
  { valor: 'curto', rotulo: 'Reels, TikTok e Shorts', ajuda: 'O app tira os trechos mais fracos até caber em 2min59.' },
  { valor: 'os_dois', rotulo: 'Os dois', ajuda: 'Sai o vídeo longo e também a versão curta (2min59), os dois em Prontos.' },
]

export interface PedacoRemovido { id: string; ini: number; fim: number; texto: string; motivo: string; devolvido: boolean }

export interface VersaoCurta {
  limite: number
  total_longo: number
  total_curto: number
  removidos: PedacoRemovido[]
  aviso?: string | null
  sugestao?: { id: string; texto: string; ini: number; fim: number } | null
}

export interface EstadoCurta {
  destino: Destino
  limite: number
  versao_curta: VersaoCurta | null
  arquivo_curto: boolean
  duracao_curta?: number | null
}

export interface MudancaCurta { destino?: Destino; devolver?: string; tirar?: string; refazer?: boolean }

let mockEstado: EstadoCurta = {
  destino: 'os_dois', limite: 179, arquivo_curto: false,
  versao_curta: {
    limite: 179, total_longo: 237.6, total_curto: 175.7, aviso: null,
    removidos: [
      { id: 'F6', ini: 51.5, fim: 58.1, texto: 'toma, toma de novo, vamo que vamo', motivo: 'bordão repetido', devolvido: false },
      { id: 'F8', ini: 61.7, fim: 68.2, texto: 'infelizmente, é isso mesmo, rapaziada', motivo: 'enchimento', devolvido: false },
      { id: 'S2', ini: 76.1, fim: 80.2, texto: '', motivo: 'silêncio longo', devolvido: false },
      { id: 'F14', ini: 94.6, fim: 102.6, texto: 'por quê? podia ter saído antes', motivo: 'desvio sem número nem emoção', devolvido: false },
      { id: 'F21', ini: 160.7, fim: 167.2, texto: 'tome de novo mais um', motivo: 'bordão repetido', devolvido: false },
    ],
  },
}

async function mock<T>(metodo: string, caminho: string, corpo?: unknown): Promise<T> {
  await new Promise((r) => setTimeout(r, 200))
  const vc = mockEstado.versao_curta!
  if (metodo === 'PUT') {
    const m = (corpo ?? {}) as MudancaCurta
    if (m.destino) mockEstado = { ...mockEstado, destino: m.destino }
    const rem = vc.removidos.map((r) => (r.id === m.devolver ? { ...r, devolvido: true } : r.id === m.tirar ? { ...r, devolvido: false } : r))
    const total = vc.total_longo - rem.filter((r) => !r.devolvido).reduce((s, r) => s + (r.fim - r.ini), 0)
    mockEstado.versao_curta = { ...vc, removidos: rem, total_curto: total,
      aviso: total > 179 ? 'Com o que você devolveu, a versão curta passa de 2:59. Tire outro pedaço para caber.' : null }
  }
  if (metodo === 'POST') mockEstado = { ...mockEstado, destino: mockEstado.destino === 'youtube' ? 'os_dois' : mockEstado.destino }
  void caminho
  return JSON.parse(JSON.stringify(mockEstado)) as T
}

function chamar<T>(metodo: string, caminho: string, corpo?: unknown): Promise<T> {
  if (MOCK) return mock<T>(metodo, caminho, corpo)
  return pedir<T>(metodo, caminho, corpo)
}

const rota = (lote: string) => `/api/lotes/${encodeURIComponent(lote)}/versao_curta`
export const apiCurta = {
  ver: (lote: string) => chamar<EstadoCurta>('GET', rota(lote)),
  mudar: (lote: string, m: MudancaCurta) => chamar<EstadoCurta>('PUT', rota(lote), m),
  gerar: (lote: string) => chamar<EstadoCurta>('POST', `${rota(lote)}/gerar`),
}
