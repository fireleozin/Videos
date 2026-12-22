// Os efeitos que dá para pôr à mão, com uma cena pequena de cada um.
import type { Op, TipoEfeitoCut } from '../../../api/tiposDestaq'
import { montadoParaFinal } from '../../../lib/destaq/edl.ts'
import type { Edl } from '../../../lib/destaq/edl.ts'
import { DUR_PADRAO } from '../../../lib/destaq/ops.ts'

export interface EfeitoLista { id: string; tipo: TipoEfeitoCut; nome: string; dica: string; campos?: Record<string, unknown> }
export const EFEITOS: EfeitoLista[] = [
  { id: 'zoom', tipo: 'zoom', nome: 'Zoom', dica: 'Aproxima e volta', campos: { intensidade: 'media' } },
  { id: 'tremor', tipo: 'tremor', nome: 'Tremor', dica: 'Sacode a imagem', campos: { intensidade: 'media' } },
  { id: 'lenta', tipo: 'velocidade', nome: 'Câmera lenta', dica: 'Mais devagar', campos: { velocidade: 0.5 } },
  { id: 'rapida', tipo: 'velocidade', nome: 'Acelerar', dica: '4x mais rápido', campos: { velocidade: 4 } },
  { id: 'congelar', tipo: 'congelar', nome: 'Congelar', dica: 'Para por um instante' },
  { id: 'replay', tipo: 'replay', nome: 'Replay', dica: 'Mostra de novo', campos: { velocidade: 0.7 } },
  { id: 'transicao', tipo: 'transicao', nome: 'Transição', dica: 'Clarão na emenda', campos: { estilo: 'flash' } },
  { id: 'raiva', tipo: 'raiva', nome: 'Raiva', dica: 'Vermelho e tremor' },
  { id: 'continua', tipo: 'continua', nome: 'To be continued', dica: 'Para, escreve e toca' },
]
export const Cena = ({ id, className }: { id: string; className?: string }) => <span aria-hidden className={`dc-cena dc-cena-${id} block shrink-0 ${className ?? ''}`}><i /><b /></span>

/** Não é efeito com hora e lugar prontos: a pessoa marca a parte em cima da prévia. */
export const BORRAR = { id: 'borrar', nome: 'Borrar uma parte', dica: 'Você marca no vídeo' }
/** `motivo`: o que já se sabe que vai ser borrado (a pessoa está marcando de novo um alvo que se perdeu) */
export const pedirArea = (detalhe?: { motivo?: string; area?: { x: number; y: number; w: number; h: number } }) => window.dispatchEvent(new CustomEvent('destaq:marcar-area', { detail: detalhe ?? null }))

/** A emenda entre dois pedaços mais perto da agulha: é onde a transição entra. null = o vídeo é um pedaço só. */
export function emendaPerto(e: Edl, t: number) {
  let melhor: { video: string; inicio: number; trecho: string } | null = null, dist = Infinity
  e.montagem.forEach((m, k) => {
    if (!k || e.montagem[k - 1].trecho === m.trecho) return
    const d = Math.abs(montadoParaFinal(e, m.em) - t)
    if (d < dist) { dist = d; melhor = { video: m.video, inicio: m.ini, trecho: m.trecho } }
  })
  return melhor as { video: string; inicio: number; trecho: string } | null
}
export const opDoEfeito = (x: EfeitoLista, onde: { video: string; inicio: number; trecho?: string }): Op =>
  ({ op: 'efeito.inserir', tipo: x.tipo, ...x.campos, ...onde, fim: onde.inicio + (x.id === 'lenta' ? 2 : DUR_PADRAO[x.tipo] ?? 2) })
