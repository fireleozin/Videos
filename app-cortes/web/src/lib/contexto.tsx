import { createContext, useContext } from 'react'
import type { ReactNode } from 'react'
import { api } from '../api/client'
import type { Atividade, Config, Sistema } from '../api/types'
import { useDados } from './hooks'

interface Ctx {
  atividade?: Atividade
  sistema?: Sistema
  /** Configuração do app (horários, redes…). Recarregada ao salvar em Configurações. */
  config?: Config
  semConexao: boolean
  atualizarAtividade: () => void
  atualizarSistema: () => void
  atualizarConfig: () => void
}
const AppCtx = createContext<Ctx>({ semConexao: false, atualizarAtividade: () => {}, atualizarSistema: () => {}, atualizarConfig: () => {} })
export const useApp = () => useContext(AppCtx)

export const HORARIOS_PADRAO = ['09:00', '12:00', '15:00', '18:00', '21:00']
export const REDES_CORTES_PADRAO = ['tiktok', 'reels', 'shorts', 'facebook']
export const REDES_EDICAO_PADRAO = ['youtube']

export function ProvedorApp({ children }: { children: ReactNode }) {
  // 2 s enquanto há trabalhos rodando; 10 s quando está tudo parado.
  const at = useDados(api.atividade, [], (d) => (d && d.trabalhos.length ? 2000 : 10000))
  const si = useDados(api.sistema, [], 60000)
  const cf = useDados(api.config, [], 120000)
  return (
    <AppCtx.Provider value={{
      atividade: at.dados, sistema: si.dados, config: cf.dados, semConexao: !!at.erro && !at.dados,
      atualizarAtividade: at.recarregar, atualizarSistema: si.recarregar, atualizarConfig: cf.recarregar,
    }}>
      {children}
    </AppCtx.Provider>
  )
}

/** Horários de postagem da configuração (fallback: os 5 do canal). */
export function useHorarios(): string[] {
  const { config } = useApp()
  return config?.horarios?.length ? [...config.horarios].sort() : HORARIOS_PADRAO
}
