// As músicas que a pessoa mandou baixar de dentro do editor. Ficam aqui, fora do painel: ele pode fechar, e a música chega do
// mesmo jeito. Ficam também no navegador, por projeto: recarregar a página no meio não perde o pedido. Cada uma leva a
// mudança pronta (`op`), feita no ponto em que a pessoa a escolheu.
import { useSyncExternalStore } from 'react'
import type { Faixa, ResultadoBusca } from '../../../api/musica'
import type { Op } from '../../../api/tiposDestaq'
import { gravarGuardado, lerGuardado } from '../../../lib/guardado'

export type MusicaEscolhida = Pick<ResultadoBusca, 'video_id' | 'titulo' | 'autor' | 'duracao'>
export interface Chegando {
  id: string; projeto: string; canal: string; musica: MusicaEscolhida; op: Op
  estado: 'baixando' | 'pronta' | 'erro'; progresso: number; erro: string
}
let lista: Chegando[] = []
let paineis = 0
/** quantas vezes seguidas a biblioteca respondeu sem ela */
const sumidas = new Map<string, number>()
const ouvintes = new Set<() => void>()
const chave = (projeto: string) => `destaq-musicas:${projeto}`
const lidos = new Set<string>()
// sem lugar para guardar no navegador, vale só o que está na memória
let guarda = true
/** O navegador é a lista de verdade: outra janela do mesmo projeto pode ter posto ou tirado uma. A que deu erro é só desta janela. */
function reler(projeto: string) {
  lidos.add(projeto)
  if (!guarda) return
  const g = lerGuardado<Chegando[]>(chave(projeto), []), l = Array.isArray(g) ? g.filter((x) => x?.projeto === projeto && !!x.id && !!x.musica && !!x.op) : []
  lista = [...lista.filter((x) => x.projeto !== projeto || (x.estado === 'erro' && !l.some((y) => y.id === x.id))), ...l]
}
function mudar(projeto: string, f: (l: Chegando[]) => Chegando[]) {
  reler(projeto)
  lista = f(lista)
  // a que deu erro já foi avisada: não volta a avisar cada vez que a página abre
  const l = lista.filter((x) => x.projeto === projeto && x.estado !== 'erro')
  gravarGuardado(chave(projeto), l.length ? l : undefined)
  guarda = !l.length || lerGuardado<Chegando[]>(chave(projeto), []).length === l.length
  ouvintes.forEach((o) => o())
}
if (typeof window !== 'undefined') window.addEventListener('storage', (e) => {
  const p = [...lidos].find((x) => e.key === null || e.key.endsWith(chave(x)))
  if (p) { reler(p); ouvintes.forEach((o) => o()) }
})
const porDono = new Map<string, { de: Chegando[]; l: Chegando[] }>()
function doProjeto(projeto: string): Chegando[] {
  if (!lidos.has(projeto)) reler(projeto)
  const x = porDono.get(projeto)
  if (x?.de === lista) return x.l
  const l = lista.filter((y) => y.projeto === projeto)
  porDono.set(projeto, { de: lista, l })
  return l
}

export const chegando = {
  por: (x: Pick<Chegando, 'id' | 'projeto' | 'canal' | 'musica' | 'op'>) => mudar(x.projeto, (l) => [...l.filter((y) => y.id !== x.id || y.projeto !== x.projeto), { ...x, estado: 'baixando', progresso: 0, erro: '' }]),
  /** false = já não estava: outra janela deste projeto tirou antes */
  tirar(x: Chegando): boolean {
    let estava = false
    mudar(x.projeto, (l) => l.filter((y) => { const e = y.id === x.id && y.projeto === x.projeto; estava ||= e; return !e }))
    return estava
  },
  /** o que a biblioteca diz agora de cada uma deste projeto */
  olhar(projeto: string, faixas: Faixa[]) {
    mudar(projeto, (l) => l.map((x) => {
      if (x.projeto !== projeto || x.estado !== 'baixando') return x
      const f = faixas.find((y) => y.id === x.id)
      const n = f ? 0 : (sumidas.get(x.id) ?? 0) + 1
      sumidas.set(x.id, n)
      if (!f) { if (n <= 6) return x; sumidas.delete(x.id); return { ...x, estado: 'erro', erro: 'O arquivo não chegou.' } }
      if (f.estado === 'erro') return { ...x, estado: 'erro', erro: f.erro }
      if (f.estado === 'baixando') return { ...x, progresso: f.progresso ?? x.progresso }
      return { ...x, estado: 'pronta', progresso: 1 }        // pronta, ou só medindo a batida: já toca
    }))
  },
  /** a lista de músicas está aberta (na tela ou no "Trocar a música")? */
  abriu: () => { paineis++; return () => { paineis-- } },
  painelAberto: () => paineis > 0,
}
export const useChegando = (projeto: string): Chegando[] =>
  useSyncExternalStore((f) => { ouvintes.add(f); return () => { ouvintes.delete(f) } }, () => doProjeto(projeto))
/** O sinal de que há música vindo, para quem fechou o painel ou recarregou a página. */
export function useBaixando(projeto: string): { nome: string; porcento: number; frase: string } | null {
  const l = useChegando(projeto).filter((x) => x.estado === 'baixando')
  if (!l.length) return null
  const nome = l.length > 1 ? `${l.length} músicas` : `“${l[0].musica.titulo}”`, porcento = Math.floor((l.reduce((s, x) => s + x.progresso, 0) / l.length) * 100)
  return { nome, porcento, frase: `Baixando ${nome} ${porcento}%` }
}
/** Uma música acabou de entrar no vídeo: o painel que esperava por ela pode fechar. */
export const MUSICA_ENTROU = 'destaq:musica-entrou'
