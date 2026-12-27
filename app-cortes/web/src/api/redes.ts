// Postar no Instagram pelo Destaq (1.8.4). A tela nunca recebe a chave de volta.
import { MOCK, pedir } from './client'

export interface ContaRede { conta: string; usuario: string; nome_pagina: string; foto?: string | null; desde?: number; recusada?: boolean }
export type EstadoPost = 'aguardando' | 'enviando' | 'processando' | 'pronto' | 'publicando' | 'publicado' | 'duvida' | 'parado' | 'cancelado'
/** estados em que o vídeo ainda vai sair sozinho */
export const NA_FILA = ['aguardando', 'enviando', 'processando', 'pronto', 'publicando']
export interface PostRede {
  /** a pessoa marcou "Já postei" */
  a_mao?: boolean
  id: string; canal: string; conta: string; usuario: string; lote: string; item_id: string; versao: 'unica' | 'curta'; titulo: string
  legenda: string; quando: number; estado: EstadoPost; erro: string | null; url: string | null; progresso: number | null
}
export interface EstadoRedes { contas: Record<string, ContaRede>; postagens: PostRede[] }
export interface PedidoPost { lote: string; item_id: string; versao?: 'curta'; legenda: string; conta: string; /** "2026-12-28T18:00"; vazio = agora */ quando?: string }

const R = '/api/redes/instagram'
const exemplo: ContaRede = { conta: '1', usuario: 'canal_exemplo', nome_pagina: 'Página de exemplo', recusada: false }
const mock: EstadoRedes = { contas: {}, postagens: [] }
const espera = <T,>(v: T) => new Promise<T>((ok) => setTimeout(() => ok(JSON.parse(JSON.stringify(v))), 250))
const mudar = (id: string, x: Partial<PostRede>) => { mock.postagens = mock.postagens.map((p) => (p.id === id ? { ...p, ...x } : p)) }

export const apiRedes = {
  estado: (): Promise<EstadoRedes> => (MOCK ? espera(mock) : pedir('GET', R)),
  chave: (canal: string, chave: string): Promise<{ contas: ContaRede[] }> => {
    if (!MOCK) return pedir('POST', `${R}/chave`, { canal, chave })
    return chave.length < 8 ? Promise.reject(new Error('Falta marcar na Meta, antes de gerar a chave: instagram_content_publish.')) : espera({ contas: [exemplo] })
  },
  escolher: (canal: string, conta: string): Promise<ContaRede> => {
    if (!MOCK) return pedir('POST', `${R}/conta`, { canal, conta })
    mock.contas[canal] = exemplo
    return espera(exemplo)
  },
  sair: (canal: string): Promise<unknown> => {
    if (!MOCK) return pedir('DELETE', `${R}/conta?canal=${encodeURIComponent(canal)}`)
    delete mock.contas[canal]
    return espera({ ok: true })
  },
  aprovar: (p: PedidoPost, canal: string): Promise<PostRede> => {
    if (!MOCK) return pedir('POST', `${R}/postagens`, p)
    const novo: PostRede = { id: `p${Date.now()}`, canal, conta: '1', usuario: 'canal_exemplo', lote: p.lote, item_id: p.item_id, versao: p.versao ?? 'unica', titulo: '',
      legenda: p.legenda, quando: p.quando ? new Date(p.quando).getTime() / 1000 : Date.now() / 1000, estado: p.quando ? 'aguardando' : 'enviando', erro: null, url: null, progresso: p.quando ? null : 0.4 }
    mock.postagens = [...mock.postagens.filter((x) => x.lote !== p.lote || x.item_id !== p.item_id), novo]
    if (!p.quando) setTimeout(() => mudar(novo.id, { estado: 'publicado', url: 'https://www.instagram.com/' }), 5000)
    return espera(novo)
  },
  cancelar: (id: string): Promise<unknown> => { if (!MOCK) return pedir('POST', `${R}/postagens/${id}/cancelar`); mudar(id, { estado: 'cancelado' }); return espera({}) },
  tentar: (id: string): Promise<unknown> => { if (!MOCK) return pedir('POST', `${R}/postagens/${id}/tentar`); mudar(id, { estado: 'enviando', erro: null }); return espera({}) },
  responder: (id: string, saiu: boolean): Promise<unknown> => {
    if (!MOCK) return pedir('POST', `${R}/postagens/${id}/responder`, { saiu })
    mudar(id, saiu ? { estado: 'publicado' } : { estado: 'parado', erro: 'Você disse que ele não saiu. Pode tentar de novo.' })
    return espera({})
  },
  /** só na demonstração: põe um post num estado para ver a tela */
  _mock: (id: string, x: Partial<PostRede>) => mudar(id, x),
}
if (MOCK) (window as unknown as { redesMock?: unknown }).redesMock = { apiRedes, mock }
