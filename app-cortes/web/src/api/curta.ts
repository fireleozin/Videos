// Destino da edição completa e versão curta até 2:59 (1.6.1, D1). Contrato em docs/API.md ("Destino e versão curta").
// No modo de demonstração (?mock=1) responde com dados de exemplo.
import { MOCK, pedir } from './client'

export type Destino = 'youtube' | 'curto' | 'os_dois'

export const DESTINOS: { valor: Destino; rotulo: string; ajuda: string }[] = [
  { valor: 'youtube', rotulo: 'YouTube (vídeo longo)', ajuda: 'Sem limite de duração.' },
  { valor: 'curto', rotulo: 'Reels, TikTok e Shorts', ajuda: 'O app tira os trechos mais fracos até caber em 2:59.' },
  { valor: 'os_dois', rotulo: 'Os dois', ajuda: 'Sai o vídeo longo e também a versão curta (até 2:59), os dois em Prontos.' },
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
  /** só a versão curta não saiu (a longa está pronta): motivo, para "Tentar de novo a versão curta" */
  erro_curta?: string | null
}

export interface MudancaCurta { destino?: Destino; devolver?: string; tirar?: string; refazer?: boolean }

const MOCK_REMOVIDOS: PedacoRemovido[] = [
  ['F6', 51.5, 58.1, 'toma, toma de novo, vamo que vamo', 'bordão repetido'],
  ['F8', 61.7, 68.2, 'infelizmente, é isso mesmo, rapaziada', 'enchimento'],
  ['S2', 69.6, 75.0, '', 'silêncio longo'],
  ['F11', 86.5, 89.9, 'por quê? podia ter saído antes', 'desvio sem número nem emoção'],
  ['F13', 106.6, 111.4, 'andar pra c*ralho, já saímos da Mercedes', 'desvio sem número nem emoção'],
  ['F15', 118.0, 124.0, 'nem sei o que falar, é isso', 'enchimento'],
  ['F17', 137.6, 139.6, 'tome-lhe', 'bordão repetido'],
  ['F21', 160.7, 167.2, 'tome de novo mais um', 'bordão repetido'],
  ['F24', 175.4, 181.8, 'vamo na sequência, tome mais um vídeo', 'bordão repetido'],
  ['F27', 193.2, 198.9, 'Big Hero', 'desvio sem número nem emoção'],
  ['F31', 228.5, 234.0, 'liberdade total', 'desvio depois do resultado'],
].map(([id, ini, fim, texto, motivo]) => ({ id, ini, fim, texto, motivo, devolvido: false }) as PedacoRemovido)
const somaFora = (r: PedacoRemovido[]) => r.filter((x) => !x.devolvido).reduce((s, x) => s + (x.fim - x.ini), 0)

let mockEstado: EstadoCurta = {
  destino: 'os_dois', limite: 179, arquivo_curto: false,
  versao_curta: { limite: 179, total_longo: 237.6, total_curto: 237.6 - somaFora(MOCK_REMOVIDOS), aviso: null, removidos: MOCK_REMOVIDOS },
}

async function mock<T>(metodo: string, caminho: string, corpo?: unknown): Promise<T> {
  await new Promise((r) => setTimeout(r, 200))
  const vc = mockEstado.versao_curta!
  if (metodo === 'PUT') {
    const m = (corpo ?? {}) as MudancaCurta
    if (m.destino) mockEstado = { ...mockEstado, destino: m.destino }
    const rem = vc.removidos.map((r) => (r.id === m.devolver ? { ...r, devolvido: true } : r.id === m.tirar ? { ...r, devolvido: false } : r))
    const total = vc.total_longo - somaFora(rem)
    mockEstado.versao_curta = { ...vc, removidos: rem, total_curto: total,
      aviso: total > 179 ? 'Com o que você devolveu, a versão curta passa de 2:59 e o Instagram não recomenda para quem não segue. Tire outro pedaço para caber.' : null,
      sugestao: total > 179 ? { id: 'F19', texto: 'mais uma corrida, bora', ini: 148.2, fim: 152.0 } : null }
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
