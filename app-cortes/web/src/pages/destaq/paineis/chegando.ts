// As músicas que a pessoa mandou baixar de dentro do editor. Ficam aqui, fora do painel: ele pode fechar, e a música chega do
// mesmo jeito. Cada uma leva a mudança pronta (`op`), feita no ponto em que a pessoa a escolheu.
import { useSyncExternalStore } from 'react'
import type { Faixa, ResultadoBusca } from '../../../api/musica'
import type { Op } from '../../../api/tiposDestaq'

export type MusicaEscolhida = Pick<ResultadoBusca, 'video_id' | 'titulo' | 'autor' | 'duracao'>
export interface Chegando {
  id: string; projeto: string; canal: string; musica: MusicaEscolhida; op: Op
  estado: 'baixando' | 'pronta' | 'erro'; progresso: number; erro: string
  /** quantas vezes seguidas a biblioteca respondeu sem ela */
  sumida: number
}
let lista: Chegando[] = []
let paineis = 0
const ouvintes = new Set<() => void>()
const mudar = (l: Chegando[]) => { lista = l; ouvintes.forEach((f) => f()) }
const porDono = new Map<string, { de: Chegando[]; l: Chegando[] }>()
function doProjeto(projeto: string): Chegando[] {
  const x = porDono.get(projeto)
  if (x?.de === lista) return x.l
  const l = lista.filter((y) => y.projeto === projeto)
  porDono.set(projeto, { de: lista, l })
  return l
}

export const chegando = {
  por: (x: Pick<Chegando, 'id' | 'projeto' | 'canal' | 'musica' | 'op'>) => mudar([...lista.filter((y) => y.id !== x.id || y.projeto !== x.projeto), { ...x, estado: 'baixando', progresso: 0, erro: '', sumida: 0 }]),
  tirar: (x: Chegando) => mudar(lista.filter((y) => y.id !== x.id || y.projeto !== x.projeto)),
  /** o que a biblioteca diz agora de cada uma deste projeto */
  olhar(projeto: string, faixas: Faixa[]) {
    mudar(lista.map((x) => {
      if (x.projeto !== projeto || x.estado !== 'baixando') return x
      const f = faixas.find((y) => y.id === x.id)
      if (!f) return x.sumida > 5 ? { ...x, estado: 'erro', erro: 'O arquivo não chegou.' } : { ...x, sumida: x.sumida + 1 }
      if (f.estado === 'erro') return { ...x, estado: 'erro', erro: f.erro }
      if (f.estado === 'baixando') return { ...x, sumida: 0, progresso: f.progresso ?? x.progresso }
      return { ...x, estado: 'pronta', progresso: 1 }        // pronta, ou só medindo a batida: já toca
    }))
  },
  /** a lista de músicas está aberta (na tela ou no "Trocar a música")? */
  abriu: () => { paineis++; return () => { paineis-- } },
  painelAberto: () => paineis > 0,
}
export const useChegando = (projeto: string): Chegando[] =>
  useSyncExternalStore((f) => { ouvintes.add(f); return () => { ouvintes.delete(f) } }, () => doProjeto(projeto))
/** Uma música acabou de entrar no vídeo: o painel que esperava por ela pode fechar. */
export const MUSICA_ENTROU = 'destaq:musica-entrou'
