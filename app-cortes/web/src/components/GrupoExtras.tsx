import { useState } from 'react'
import type { ReactNode } from 'react'
import { ChevronDown } from 'lucide-react'
import { cx } from '../lib/formato'
import { Botao } from './ui'

/** Grupo recolhido no fim de uma lista ("Mais sugestões (12)"). Abre ali mesmo, empurrando o resto. */
export function GrupoExtras({ titulo, n, resumo, aberto, mudar, children, className }: {
  titulo: string
  n: number
  resumo?: string
  aberto: boolean
  mudar: (v: boolean) => void
  children: ReactNode
  className?: string
}) {
  if (n <= 0) return null
  return (
    <section className={cx('mt-6', className)}>
      <button type="button" onClick={() => mudar(!aberto)} aria-expanded={aberto}
        className="flex w-full items-center gap-2 rounded-xl border border-linha bg-painel px-4 py-3 text-left hover:border-linha2">
        <ChevronDown className={cx('h-4 w-4 shrink-0 text-texto2 transition-transform', aberto && 'rotate-180')} />
        <span className="whitespace-nowrap text-[14px] font-medium">{titulo} <span className="num text-texto2">({n})</span></span>
        {resumo && <span className="min-w-0 truncate text-[13px] text-texto3">· {resumo}</span>}
      </button>
      {aberto && <div className="mt-3 space-y-5">{children}</div>}
    </section>
  )
}

/** Parte dentro do grupo (ex.: "Reservas", "Outras ideias"), mostrando 5 de cada vez. */
export function ParteExtras<T>({ titulo, descricao, itens, render, passo = 5 }: {
  titulo: string
  descricao?: string
  itens: T[]
  render: (item: T) => ReactNode
  passo?: number
}) {
  const [quantos, setQuantos] = useState(passo)
  if (!itens.length) return null
  const falta = itens.length - quantos
  return (
    <div>
      <div className="mb-2 flex items-baseline gap-2 px-1">
        <h3 className="text-[13px] font-semibold text-texto">{titulo} <span className="num font-normal text-texto3">({itens.length})</span></h3>
        {descricao && <span className="truncate text-[12px] text-texto3">{descricao}</span>}
      </div>
      <ul className="divide-y divide-linha overflow-hidden rounded-xl border border-linha bg-painel">
        {itens.slice(0, quantos).map(render)}
      </ul>
      {falta > 0 && (
        <Botao tam="sm" variante="fantasma" className="mt-1.5" onClick={() => setQuantos((q) => q + passo)}>
          Mostrar mais {Math.min(passo, falta)}
        </Botao>
      )}
    </div>
  )
}
