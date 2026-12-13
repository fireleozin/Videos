import { createContext, useContext } from 'react'
import type { ReactNode } from 'react'
import { api } from '../api/client'
import type { Atividade, Sistema } from '../api/types'
import { useDados } from './hooks'

interface Ctx {
  atividade?: Atividade
  sistema?: Sistema
  semConexao: boolean
  atualizarAtividade: () => void
  atualizarSistema: () => void
}
const AppCtx = createContext<Ctx>({ semConexao: false, atualizarAtividade: () => {}, atualizarSistema: () => {} })
export const useApp = () => useContext(AppCtx)

export function ProvedorApp({ children }: { children: ReactNode }) {
  // 2 s enquanto há trabalhos rodando; 10 s quando está tudo parado.
  const at = useDados(api.atividade, [], (d) => (d && d.trabalhos.length ? 2000 : 10000))
  const si = useDados(api.sistema, [], 60000)
  return (
    <AppCtx.Provider value={{ atividade: at.dados, sistema: si.dados, semConexao: !!at.erro && !at.dados, atualizarAtividade: at.recarregar, atualizarSistema: si.recarregar }}>
      {children}
    </AppCtx.Provider>
  )
}
