import { useEffect, useRef, useState } from 'react'
import type { LucideIcon } from 'lucide-react'
import { ChevronDown, Loader2, MoreHorizontal } from 'lucide-react'
import { useFora } from '../lib/hooks'
import { cx } from '../lib/formato'

export interface ItemMenu {
  icone: LucideIcon
  rotulo: string
  /** uma frase do que acontece (fica à vista, embaixo do nome) */
  dica?: string
  fazer: () => void
  carregando?: boolean
  desligado?: boolean
}

/** Botão "Mais" com as ações menos usadas. Abre embaixo, alinhado à direita; setas, Enter e Esc funcionam. */
export function MenuMais({ itens, rotulo = 'Mais', className }: { itens: ItemMenu[]; rotulo?: string; className?: string }) {
  const [aberto, setAberto] = useState(false)
  const botao = useRef<HTMLButtonElement>(null)
  const lista = useRef<HTMLDivElement>(null)
  const fechar = (devolver = true) => { setAberto(false); if (devolver) botao.current?.focus() }
  const ref = useFora<HTMLDivElement>(aberto, () => fechar(false))
  useEffect(() => {
    if (aberto) lista.current?.querySelector<HTMLButtonElement>('[role="menuitem"]:not([disabled])')?.focus()
  }, [aberto])
  function teclas(e: React.KeyboardEvent) {
    const bts = [...(lista.current?.querySelectorAll<HTMLButtonElement>('[role="menuitem"]:not([disabled])') ?? [])]
    const i = bts.indexOf(document.activeElement as HTMLButtonElement)
    if (e.key === 'ArrowDown') { e.preventDefault(); bts[(i + 1) % bts.length]?.focus() }
    else if (e.key === 'ArrowUp') { e.preventDefault(); bts[(i - 1 + bts.length) % bts.length]?.focus() }
    else if (e.key === 'Escape') { e.stopPropagation(); fechar() }
    else if (e.key === 'Tab') setAberto(false)
  }
  if (!itens.length) return null
  return (
    <div ref={ref} className={cx('relative', className)}>
      <button ref={botao} type="button" aria-haspopup="menu" aria-expanded={aberto} onClick={() => setAberto((a) => !a)}
        className={cx('inline-flex h-8 items-center gap-1.5 rounded-lg px-2.5 text-[13px] font-medium transition-colors',
          aberto ? 'bg-painel2 text-texto' : 'text-texto2 hover:bg-painel2 hover:text-texto')}>
        <MoreHorizontal className="h-4 w-4" aria-hidden />{rotulo}
        <ChevronDown className={cx('h-3.5 w-3.5 transition-transform', aberto && 'rotate-180')} aria-hidden />
      </button>
      {aberto && (
        <div ref={lista} role="menu" onKeyDown={teclas}
          className="absolute right-0 top-full z-30 mt-1.5 w-[300px] animate-entra rounded-xl border border-linha2 bg-painel p-1.5 shadow-flutua">
          {itens.map((it) => (
            <button key={it.rotulo} type="button" role="menuitem" disabled={it.desligado || it.carregando}
              onClick={() => { fechar(); it.fazer() }}
              className="flex w-full items-start gap-2.5 rounded-lg px-2.5 py-2 text-left hover:bg-painel2 focus-visible:bg-painel2 focus-visible:outline-none disabled:opacity-50">
              {it.carregando ? <Loader2 className="mt-0.5 h-4 w-4 shrink-0 animate-spin text-texto2" aria-hidden /> : <it.icone className="mt-0.5 h-4 w-4 shrink-0 text-texto2" aria-hidden />}
              <span className="min-w-0">
                <span className="block text-[13px] font-medium text-texto">{it.rotulo}</span>
                {it.dica && <span className="block text-[12px] leading-4 text-texto3">{it.dica}</span>}
              </span>
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
