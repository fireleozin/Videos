// A frase e os botões embaixo do vídeo enquanto a pessoa marca, mira ou move a imagem.
import type { ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { cx } from '../../../lib/formato'
import { useEditor } from '../editor'

export function BarraMarcar({ onde, frase, meio, children }: { onde: HTMLElement | null; frase: string; meio?: ReactNode; children: ReactNode }) {
  const { largura } = useEditor()
  const celular = largura === 'celular'
  return onde && createPortal(
    <div data-barra-marcar className={cx('flex flex-wrap items-center gap-x-3 gap-y-1.5 border-t border-linha bg-painel px-3 pb-[max(4px,env(safe-area-inset-bottom))] pt-1', celular ? 'min-h-[52px] [&_button]:!min-h-11' : 'min-h-11')}>
      <p role="status" className="min-w-[180px] flex-1 text-[13px] leading-[18px] text-texto">{frase}</p>
      {meio && <div className={cx(celular && 'max-[559px]:w-full')}>{meio}</div>}
      <span className={cx('ml-auto flex gap-2', celular && 'max-[559px]:w-full max-[559px]:[&>button:not([title])]:flex-1')}>{children}</span>
    </div>, onde)
}
