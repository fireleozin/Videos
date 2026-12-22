// Botão do celular com o desenho em cima e o nome embaixo: no dedo não há dica para dizer o que ele faz.
import type { ButtonHTMLAttributes } from 'react'
import type { LucideIcon } from 'lucide-react'
import { cx } from '../../../lib/formato'

export function BotaoNome({ icone: Icone, nome, className, ...p }: { icone: LucideIcon; nome: string } & ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button type="button" {...p} className={cx('inline-flex h-11 min-w-[52px] shrink-0 flex-col items-center justify-center gap-0.5 rounded-lg border border-linha px-1.5 text-[12px] font-medium leading-[14px] text-texto hover:bg-painel2 disabled:cursor-not-allowed disabled:opacity-50', className)}>
      <Icone className="h-[18px] w-[18px]" aria-hidden />{nome}
    </button>
  )
}
