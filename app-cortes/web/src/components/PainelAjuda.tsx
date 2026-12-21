import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { CircleHelp } from 'lucide-react'
import { BotaoFecharAjuda } from './Dica'

/** Gaveta "Como funciona" (380 px, à direita). Fecha com Esc, com o X ou clicando fora. */
export function PainelAjuda({ aberto, fechar, titulo, children }: { aberto: boolean; fechar: () => void; titulo: string; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!aberto) return
    const origem = document.activeElement as HTMLElement | null      // o botão "Como funciona" recebe o foco de volta
    ref.current?.focus()
    return () => { if (origem && document.contains(origem)) setTimeout(() => origem.focus({ preventScroll: true }), 0) }
  }, [aberto])
  useEffect(() => {
    if (!aberto) return
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && fechar()
    document.addEventListener('keydown', esc)
    return () => document.removeEventListener('keydown', esc)
  }, [aberto, fechar])
  if (!aberto) return null
  return createPortal(
    <div className="fixed inset-0 z-50 bg-veu-leve" onMouseDown={fechar}>
      <aside ref={ref} tabIndex={-1} role="dialog" aria-modal="true" aria-label={titulo} onMouseDown={(e) => e.stopPropagation()}
        className="absolute inset-y-0 right-0 flex w-[380px] max-w-full animate-entra flex-col border-l border-linha2 bg-painel shadow-flutua outline-none">
        <div className="flex shrink-0 items-center justify-between gap-3 border-b border-linha px-5 py-3.5">
          <h2 className="flex items-center gap-2 text-[15px] font-semibold"><CircleHelp className="h-4 w-4 text-primario-claro" />{titulo}</h2>
          <BotaoFecharAjuda fechar={fechar} />
        </div>
        <div className="min-h-0 flex-1 space-y-5 overflow-y-auto px-5 py-4 text-[13px] leading-5 text-texto2">{children}</div>
      </aside>
    </div>,
    document.body,
  )
}

/** Parte da gaveta: um título curto e o texto. */
export function TopicoAjuda({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <section>
      <h3 className="mb-1 text-[14px] font-semibold text-texto">{titulo}</h3>
      <div className="space-y-1.5">{children}</div>
    </section>
  )
}

/** Botão "?" Como funciona + a gaveta. */
export function BotaoAjuda({ titulo, children }: { titulo: string; children: ReactNode }) {
  const [aberto, setAberto] = useState(false)
  return (
    <>
      <button type="button" onClick={() => setAberto(true)} aria-haspopup="dialog"
        className="inline-flex h-9 items-center gap-1.5 rounded-[10px] px-2.5 text-[14px] font-medium text-texto2 hover:bg-painel2 hover:text-texto">
        <CircleHelp className="h-4 w-4" />Como funciona
      </button>
      <PainelAjuda aberto={aberto} fechar={() => setAberto(false)} titulo={titulo}>{children}</PainelAjuda>
    </>
  )
}
