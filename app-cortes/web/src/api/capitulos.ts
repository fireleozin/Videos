// Capítulos do vídeo longo do YouTube (1.6.2, R2). Contrato em docs/API.md ("Capítulos do YouTube").
// No modo de demonstração (?mock=1) responde com dados de exemplo.
import { MOCK, pedir } from './client'

export interface CapituloYT { chave: string; t: number; titulo: string; auto: string; removido: boolean }

export interface EstadoCapitulos {
  ligado: boolean
  /** true = tempos do vídeo já gerado; false = estimativa antes de gerar */
  real: boolean
  lista: CapituloYT[]
  /** o que vai na descrição (vazio quando desligado ou fora das regras do YouTube) */
  validos: { t: number; titulo: string }[]
  aviso: string | null
  texto: string
  destino: 'youtube' | 'curto' | 'os_dois'
  sem_capitulos_no_destino: boolean
  regras: string
}

export interface MudancaCapitulos { ligado?: boolean; renomear?: { chave: string; titulo: string }; remover?: string; devolver?: string; restaurar?: boolean }

let mockEstado: EstadoCapitulos = {
  ligado: true, real: false, destino: 'os_dois', sem_capitulos_no_destino: false, aviso: null,
  regras: 'O primeiro em 0:00, pelo menos 3 capítulos e cada um com 10 s ou mais.',
  lista: [
    { chave: 'A meta do dia', t: 0, titulo: 'A meta do dia', auto: 'A meta do dia', removido: false },
    { chave: 'Corrida pro aeroporto', t: 74, titulo: 'Corrida pro aeroporto', auto: 'Corrida pro aeroporto', removido: false },
    { chave: 'Parada no posto', t: 191, titulo: 'Parada no posto', auto: 'Parada no posto', removido: false },
    { chave: 'Fechamento: R$ 412', t: 305, titulo: 'Fechamento: R$ 412', auto: 'Fechamento: R$ 412', removido: false },
  ], validos: [], texto: '',
}

function recalc(e: EstadoCapitulos): EstadoCapitulos {
  const ficam = e.lista.filter((c) => !c.removido).map((c, i) => ({ t: i === 0 ? 0 : c.t, titulo: c.titulo }))
  const ok = ficam.length >= 3
  return { ...e, validos: ok && e.ligado ? ficam : [], aviso: ok ? null : 'Não deu para montar 3 capítulos de 10 s ou mais (regra do YouTube): o vídeo vai sem capítulos na descrição.',
    texto: ok ? ficam.map((c) => `${Math.floor(c.t / 60)}:${String(Math.floor(c.t % 60)).padStart(2, '0')} ${c.titulo}`).join('\n') : '' }
}

async function mock(m?: MudancaCapitulos): Promise<EstadoCapitulos> {
  await new Promise((r) => setTimeout(r, 150))
  if (m) {
    let l = mockEstado.lista
    if (m.renomear) l = l.map((c) => (c.chave === m.renomear!.chave ? { ...c, titulo: m.renomear!.titulo.trim() || c.auto } : c))
    if (m.remover) l = l.map((c) => (c.chave === m.remover ? { ...c, removido: true } : c))
    if (m.devolver) l = l.map((c) => (c.chave === m.devolver ? { ...c, removido: false } : c))
    if (m.restaurar) l = l.map((c) => ({ ...c, titulo: c.auto, removido: false }))
    mockEstado = { ...mockEstado, lista: l, ligado: m.ligado ?? mockEstado.ligado }
  }
  mockEstado = recalc(mockEstado)
  return JSON.parse(JSON.stringify(mockEstado)) as EstadoCapitulos
}

const rota = (lote: string) => `/api/lotes/${encodeURIComponent(lote)}/capitulos`
export const apiCapitulos = {
  ver: (lote: string) => (MOCK ? mock() : pedir<EstadoCapitulos>('GET', rota(lote))),
  mudar: (lote: string, m: MudancaCapitulos) => (MOCK ? mock(m) : pedir<EstadoCapitulos>('PUT', rota(lote), m)),
}
