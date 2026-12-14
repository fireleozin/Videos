import { ArrowDown } from 'lucide-react'
import { cx } from '../lib/formato'

export interface BlocoLinha {
  rotulo: string
  /** largura relativa (ex.: segundos) */
  peso: number
  /** a parte que muda de lugar (fica na cor de destaque) */
  destaque?: boolean
  /** parte que some (riscada) */
  some?: boolean
}

function Linha({ titulo, blocos }: { titulo: string; blocos: BlocoLinha[] }) {
  return (
    <div className="flex items-center gap-3">
      <span className="w-[52px] shrink-0 text-[12px] font-medium text-texto3">{titulo}</span>
      <div className="flex h-8 min-w-0 flex-1 gap-[3px]" aria-hidden>
        {blocos.map((b, i) => (
          <span key={i} style={{ flexGrow: b.peso, flexBasis: 0 }}
            className={cx('flex min-w-0 items-center justify-center overflow-hidden rounded-md px-1.5 text-[12px] font-medium',
              b.destaque ? 'bg-atencao/20 text-texto shadow-[inset_0_0_0_1px_rgb(var(--atencao)/.55)]'
                : b.some ? 'bg-painel3/50 text-texto3 line-through' : 'bg-painel3 text-texto2')}>
            <span className="truncate">{b.rotulo}</span>
          </span>
        ))}
      </div>
    </div>
  )
}

/** Esquema "antes → depois" de uma mudança no vídeo (ex.: a abertura forte leva a melhor frase para o começo).
 *  É só um desenho: não toca nada. A descrição em texto vai no `resumo` (lida pelo leitor de tela). */
export function AntesDepois({ antes, depois, resumo, className }: { antes: BlocoLinha[]; depois: BlocoLinha[]; resumo: string; className?: string }) {
  return (
    <figure className={cx('rounded-xl border border-linha bg-painel2/40 p-3', className)}>
      <div className="space-y-1.5">
        <Linha titulo="Antes" blocos={antes} />
        <div className="flex pl-[64px]" aria-hidden><ArrowDown className="h-3.5 w-3.5 text-texto3" /></div>
        <Linha titulo="Depois" blocos={depois} />
      </div>
      <figcaption className="mt-2 text-[12px] leading-[18px] text-texto3">{resumo}</figcaption>
    </figure>
  )
}
