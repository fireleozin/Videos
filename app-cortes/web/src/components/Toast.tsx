import { createContext, useCallback, useContext, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react'
import { cx } from '../lib/formato'
import { ErroApi } from '../api/client'

type Tipo = 'ok' | 'erro' | 'info'
interface Item { id: number; tipo: Tipo; texto: string }

interface Api {
  ok: (t: string) => void
  erro: (t: unknown) => void
  info: (t: string) => void
}
const Ctx = createContext<Api>({ ok: () => {}, erro: () => {}, info: () => {} })
export const useToast = () => useContext(Ctx)

let seq = 0
export function ProvedorToast({ children }: { children: ReactNode }) {
  const [itens, setItens] = useState<Item[]>([])
  const tirar = useCallback((id: number) => setItens((l) => l.filter((i) => i.id !== id)), [])
  const por = useCallback(
    (tipo: Tipo, texto: string) => {
      const id = ++seq
      setItens((l) => [...l.slice(-3), { id, tipo, texto }])
      setTimeout(() => tirar(id), tipo === 'erro' ? 7000 : 3200)
    },
    [tirar],
  )
  const api = useMemo<Api>(
    () => ({
      ok: (t) => por('ok', t),
      info: (t) => por('info', t),
      erro: (e) => por('erro', e instanceof ErroApi || e instanceof Error ? e.message : String(e)),
    }),
    [por],
  )
  return (
    <Ctx.Provider value={api}>
      {children}
      <div className="pointer-events-none fixed bottom-5 right-5 z-[60] flex w-[380px] flex-col gap-2" aria-live="polite">
        {itens.map((i) => {
          const Icone = i.tipo === 'ok' ? CheckCircle2 : i.tipo === 'erro' ? AlertCircle : Info
          return (
            <div key={i.id} className="pointer-events-auto flex animate-entra items-start gap-3 rounded-xl border border-linha2 bg-painel2 px-3.5 py-3 shadow-flutua">
              <Icone className={cx('mt-0.5 h-4 w-4 shrink-0', i.tipo === 'ok' ? 'text-verde' : i.tipo === 'erro' ? 'text-vermelho' : 'text-violeta-claro')} />
              <p className="min-w-0 flex-1 text-[13px] leading-5 text-texto">{i.texto}</p>
              <button aria-label="Fechar aviso" onClick={() => tirar(i.id)} className="text-texto3 hover:text-texto"><X className="h-4 w-4" /></button>
            </div>
          )
        })}
      </div>
    </Ctx.Provider>
  )
}
