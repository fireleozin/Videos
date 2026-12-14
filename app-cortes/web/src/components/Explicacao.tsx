import { useId, useState } from 'react'
import type { ReactNode } from 'react'
import { ChevronDown, CircleHelp } from 'lucide-react'
import { cx } from '../lib/formato'

/** "O que é isso?" que abre ali mesmo (empurra o conteúdo; nada flutuando por cima), com texto e exemplo visual.
 *  Numa linha com outros botões, use className="contents" e a linha com flex-wrap: o conteúdo desce para baixo dela. */
export function Explicacao({ pergunta, children, className }: { pergunta: string; children: ReactNode; className?: string }) {
  const [aberta, setAberta] = useState(false)
  const id = useId()
  return (
    <div className={className}>
      <button type="button" aria-expanded={aberta} aria-controls={id} onClick={(e) => { e.stopPropagation(); setAberta((a) => !a) }}
        className="-ml-1.5 inline-flex h-8 items-center gap-1.5 rounded-lg px-1.5 text-[13px] text-texto2 hover:bg-painel2 hover:text-texto">
        <CircleHelp className="h-3.5 w-3.5 shrink-0" aria-hidden />{pergunta}
        <ChevronDown className={cx('h-3.5 w-3.5 shrink-0 transition-transform', aberta && 'rotate-180')} aria-hidden />
      </button>
      {aberta && <div id={id} className="mt-1 w-full basis-full animate-entra text-[13px] leading-5 text-texto2">{children}</div>}
    </div>
  )
}
