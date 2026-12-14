import type { ReactNode } from 'react'
import { Lightbulb, X } from 'lucide-react'
import { cx } from '../lib/formato'
import { useGuardado, useNovo } from '../lib/guardado'

/** Dica curta com "Entendi" (no máximo uma por tela). Some para sempre neste navegador depois do "Entendi". */
export function Dica({ id, titulo, children, className }: { id: string; titulo?: string; children: ReactNode; className?: string }) {
  const [vista, setVista] = useGuardado(`dica:${id}`, false)
  if (vista) return null
  return (
    <div role="note" className={cx('flex items-start gap-3 rounded-xl border border-info/25 bg-info/[0.06] px-3.5 py-2.5', className)}>
      <Lightbulb className="mt-0.5 h-4 w-4 shrink-0 text-info" aria-hidden />
      <div className="min-w-0 flex-1 text-[13px] leading-5 text-texto2">
        {titulo && <span className="font-medium text-texto">{titulo} </span>}
        {children}
      </div>
      <button type="button" onClick={() => setVista(true)}
        className="-my-1 inline-flex h-8 shrink-0 items-center gap-1 rounded-lg px-2.5 text-[13px] font-medium text-texto hover:bg-painel3">
        Entendi
      </button>
    </div>
  )
}

/** Selo "Novo" ao lado de algo da 1.4.0: some no primeiro uso (chame `usar` do useNovo) ou em 7 dias. */
export function SeloNovo({ id, className }: { id: string; className?: string }) {
  const { mostrar } = useNovo(id)
  if (!mostrar) return null
  return (
    <span className={cx('inline-flex h-[18px] items-center rounded-full bg-info/15 px-1.5 text-[11px] font-semibold uppercase tracking-[0.04em] text-info', className)}>
      Novo
    </span>
  )
}

/** Botão para fechar um bloco de ajuda (gaveta, checklist). */
export function BotaoFecharAjuda({ fechar, rotulo = 'Fechar' }: { fechar: () => void; rotulo?: string }) {
  return (
    <button type="button" aria-label={rotulo} title={rotulo} onClick={fechar}
      className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-texto3 hover:bg-painel3 hover:text-texto">
      <X className="h-4 w-4" />
    </button>
  )
}
