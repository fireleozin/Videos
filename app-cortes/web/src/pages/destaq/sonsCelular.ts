// Som que veio do celular: vai para os arquivos do projeto, nunca para a lista de vídeos. Fica lembrado neste navegador até a
// pessoa pôr no vídeo, para não se perder se ela fechar a janela ou se o projeto ainda não existir.
import { useSyncExternalStore } from 'react'
import { apiDestaq } from '../../api/destaq'
import type { ArquivoEscolhido, OpcaoAcervo } from '../../api/tiposDestaq'
import { gravarGuardado, lerGuardado } from '../../lib/guardado'

export const ehSom = (nome: string) => /\.(m4a|mp3|wav|aac|ogg)$/i.test(nome)
export type SomSolto = Pick<ArquivoEscolhido, 'caminho' | 'nome'>
export interface SomCelular extends SomSolto {
  /** já está nos arquivos do projeto */
  x?: OpcaoAcervo
  /** a pessoa fechou o aviso: continua em Colocar, Som e Narração */
  visto?: boolean
}
const VAZIA: SomCelular[] = [], listas = new Map<string, SomCelular[]>(), ouvintes = new Set<() => void>()
const chave = (projeto: string) => `destaq-sons:${projeto}`
function ler(projeto: string): SomCelular[] {
  if (!listas.has(projeto)) {
    const l = lerGuardado<SomCelular[]>(chave(projeto), VAZIA)
    listas.set(projeto, Array.isArray(l) ? l.filter((s) => typeof s?.caminho === 'string' && typeof s.nome === 'string') : VAZIA)
  }
  return listas.get(projeto)!
}
function gravar(projeto: string, l: SomCelular[]) { listas.set(projeto, l); gravarGuardado(chave(projeto), l.length ? l : undefined); ouvintes.forEach((f) => f()) }
const trocar = (projeto: string, caminho: string, m: Partial<SomCelular>) => gravar(projeto, ler(projeto).map((s) => (s.caminho === caminho ? { ...s, ...m } : s)))
const indo = new Map<string, Promise<OpcaoAcervo>>()

export const sonsCelular = {
  guardar(projeto: string, novos: SomSolto[]) {
    const l = ler(projeto), entra = novos.filter((n, k) => !l.some((s) => s.caminho === n.caminho) && novos.findIndex((y) => y.caminho === n.caminho) === k)
    if (entra.length) gravar(projeto, [...l, ...entra.map(({ caminho, nome }) => ({ caminho, nome }))])
  },
  tirar: (projeto: string, caminho: string) => gravar(projeto, ler(projeto).filter((s) => s.caminho !== caminho)),
  fechar: (projeto: string, caminho: string) => trocar(projeto, caminho, { visto: true }),
  /** põe nos arquivos do projeto, uma vez só */
  trazer(projeto: string, s: SomCelular): Promise<OpcaoAcervo> {
    if (s.x) return Promise.resolve(s.x)
    const k = `${projeto}|${s.caminho}`
    if (!indo.has(k)) indo.set(k, apiDestaq.arquivo(projeto, { caminho: s.caminho }).then(({ url: _url, ...x }) => { trocar(projeto, s.caminho, { x }); return x }).finally(() => indo.delete(k)))
    return indo.get(k)!
  },
}
export const useSonsCelular = (projeto: string): SomCelular[] =>
  useSyncExternalStore((f) => { ouvintes.add(f); return () => { ouvintes.delete(f) } }, () => ler(projeto))
