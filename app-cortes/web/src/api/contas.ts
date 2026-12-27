// "Entrar nas suas contas" (1.8.3): login no YouTube e no Instagram para baixar o que pede conta. A tela nunca recebe o login.
import { MOCK, pedir } from './client'

export type SiteConta = 'youtube' | 'instagram'
export interface ContaSite {
  id: SiteConta
  nome: string
  conectada: boolean
  desde: number | null
  /** o site deixou de aceitar: precisa entrar de novo */
  recusada: boolean
  /** a janela de login está aberta agora */
  entrando: boolean
  /** a janela fechou e o app está conferindo */
  conferindo?: boolean
  aviso: string | null
}
export interface ContasSites { sites: ContaSite[] }

let mock: ContaSite[] = [
  { id: 'youtube', nome: 'YouTube', conectada: false, desde: null, recusada: false, entrando: false, aviso: null },
  { id: 'instagram', nome: 'Instagram', conectada: false, desde: null, recusada: false, entrando: false, aviso: null },
]
const muda = (id: string, x: Partial<ContaSite>) => { mock = mock.map((s) => (s.id === id ? { ...s, ...x } : s)) }
const espera = () => new Promise<ContasSites>((ok) => setTimeout(() => ok({ sites: mock.map((s) => ({ ...s })) }), 200))

export const apiContas = {
  listar: (): Promise<ContasSites> => (MOCK ? espera() : pedir('GET', '/api/contas')),
  entrar: (id: SiteConta): Promise<ContasSites> => {
    if (!MOCK) return pedir('POST', `/api/contas/${id}/entrar`)
    muda(id, { entrando: true, aviso: null })
    setTimeout(() => { if (mock.find((s) => s.id === id)?.entrando) muda(id, { entrando: false, conferindo: false, conectada: true, recusada: false, desde: Date.now() / 1000 }) }, 4000)
    return espera()
  },
  /** "Já entrei": fecha a janela e confere */
  pronto: (): Promise<ContasSites> => {
    if (!MOCK) return pedir('POST', '/api/contas/pronto')
    mock = mock.map((s) => (s.entrando ? { ...s, conferindo: true } : s))
    return espera()
  },
  cancelar: (): Promise<ContasSites> => {
    if (!MOCK) return pedir('POST', '/api/contas/cancelar')
    mock = mock.map((s) => (s.entrando ? { ...s, entrando: false, aviso: 'Login cancelado.' } : s))
    return espera()
  },
  sair: (id: SiteConta): Promise<ContasSites> => {
    if (!MOCK) return pedir('DELETE', `/api/contas/${id}`)
    muda(id, { conectada: false, recusada: false, desde: null })
    return espera()
  },
}
