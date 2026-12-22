// Quadro que abre junto de um botão. No celular vira folha embaixo. Esc, clique fora e Tab funcionam em todos.
import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import type { ReactNode, RefObject } from 'react'
import { createPortal } from 'react-dom'
import { cx } from '../../../lib/formato'

// Clique ou toque duplo: o primeiro troca o que está no quadro, e o segundo cairia no que acabou de aparecer debaixo do dedo.
// Vale para o mesmo lugar da tela, logo em seguida; o teclado (detail 0) não entra na conta.
let ultimo = { x: 0, y: 0, em: -1e4 }, trocouEm = 0
if (typeof window !== 'undefined') window.addEventListener('click', (e) => {
  if (!e.detail) return
  const u = ultimo
  if (trocouEm >= u.em && e.timeStamp - u.em < 500 && Math.hypot(e.clientX - u.x, e.clientY - u.y) < 24 && (e.target as Element).closest?.('[data-flutuante]')) { e.preventDefault(); e.stopPropagation() }
  else ultimo = { x: e.clientX, y: e.clientY, em: e.timeStamp }
}, true)

export function Flutuante({ ancora, fechar, rotulo, folha, largura = 280, aoEsc, children, className, chave }:
  { ancora: RefObject<HTMLElement>; fechar: () => void; rotulo: string; /** celular: folha embaixo */ folha?: boolean; largura?: number
    /** devolve true quando o Esc só voltou um passo */
    aoEsc?: () => boolean; children: ReactNode; className?: string; /** muda quando o conteúdo troca: mede de novo e põe o foco no começo */ chave?: string }) {
  const ref = useRef<HTMLDivElement>(null)
  const [lugar, setLugar] = useState<React.CSSProperties>({ opacity: 0 })        // (escondido de verdade não aceitaria o foco)
  const f = useRef({ fechar, aoEsc })
  f.current = { fechar, aoEsc }

  useLayoutEffect(() => { trocouEm = performance.now() }, [chave])
  useLayoutEffect(() => {
    if (folha) { setLugar({}); return }
    let subiu = false
    const medir = () => {
      const a = ancora.current?.getBoundingClientRect(), el = ref.current
      if (!a || !el) return
      const w = Math.min(largura, window.innerWidth - 16), acima = a.top - 14, abaixo = window.innerHeight - a.bottom - 14
      // a altura sem o limite: com ele, a lista que rola por dentro sempre parece caber
      const limite = el.style.maxHeight
      el.style.maxHeight = 'none'
      const h = el.offsetHeight
      el.style.maxHeight = limite
      // o conteúdo chega depois (músicas, busca): pode subir, mas não fica trocando de lado enquanto a pessoa digita
      const sobe = subiu = subiu || (abaixo < h && acima > abaixo)
      setLugar({ width: w, left: Math.min(Math.max(8, a.left), window.innerWidth - w - 8), maxHeight: Math.max(sobe ? acima : abaixo, 160), ...(sobe ? { bottom: window.innerHeight - a.top + 6 } : { top: a.bottom + 6 }) })
    }
    medir()
    const ro = new ResizeObserver(medir)
    if (ref.current?.firstElementChild) ro.observe(ref.current.firstElementChild)
    window.addEventListener('resize', medir)
    return () => { ro.disconnect(); window.removeEventListener('resize', medir) }
  }, [ancora, folha, largura, chave])

  useEffect(() => {
    const el = ref.current
    if (el && !el.contains(document.activeElement)) (['[data-foco]', '[role="radio"][tabindex="0"]', '[role="menuitem"]', 'button'].map((x) => el.querySelector<HTMLElement>(x)).find(Boolean) ?? el).focus({ preventScroll: true })
  }, [chave])

  useEffect(() => {
    const fora = (e: PointerEvent) => { const t = e.target as Node; if (!ref.current?.contains(t) && !ancora.current?.contains(t)) f.current.fechar() }
    const esc = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return
      e.preventDefault(); e.stopPropagation()
      if (!f.current.aoEsc?.()) f.current.fechar()
    }
    document.addEventListener('pointerdown', fora, true)
    document.addEventListener('keydown', esc, true)
    const origem = ancora.current
    return () => {
      document.removeEventListener('pointerdown', fora, true)
      document.removeEventListener('keydown', esc, true)
      // o foco volta para quem abriu, se não foi para outro lugar
      if (!document.activeElement || document.activeElement === document.body) (origem?.querySelector<HTMLElement>('button') ?? origem)?.focus({ preventScroll: true })
    }
  }, [ancora])

  const teclas = (e: React.KeyboardEvent) => {
    const el = ref.current!
    if (e.key === 'Tab') {
      const l = [...el.querySelectorAll<HTMLElement>('button, input, a[href], [tabindex="0"]')].filter((x) => x.tabIndex >= 0 && !(x as HTMLButtonElement).disabled && x.offsetParent)
      const k = l.indexOf(document.activeElement as HTMLElement)
      if (l.length && (e.shiftKey ? k <= 0 : k === l.length - 1)) { e.preventDefault(); l[e.shiftKey ? l.length - 1 : 0].focus() }
    }
    const itens = [...el.querySelectorAll<HTMLElement>('[data-seta]:not(:disabled)')]
    const i = itens.indexOf(document.activeElement as HTMLElement)
    if (i >= 0 && ['ArrowDown', 'ArrowUp', 'ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(e.key)) {
      e.preventDefault()
      const grade = el.querySelector('[data-colunas]'), col = grade ? getComputedStyle(grade).gridTemplateColumns.split(' ').length : 1
      const d = { ArrowDown: col, ArrowUp: -col, ArrowRight: 1, ArrowLeft: -1 }[e.key]
      itens[e.key === 'Home' ? 0 : e.key === 'End' ? itens.length - 1 : Math.min(Math.max(i + d!, 0), itens.length - 1)]?.focus()
    }
    // as teclas daqui não viram atalho do editor
    if (!e.ctrlKey && !e.metaKey) e.stopPropagation()
  }
  const quadro = (
    <div ref={ref} data-flutuante role="dialog" aria-modal={folha || undefined} aria-label={rotulo} tabIndex={-1} onKeyDown={teclas} style={lugar}
      className={cx('dc-toque fixed z-40 flex flex-col overflow-hidden border border-linha2 bg-painel shadow-flutua outline-none',
        folha ? 'inset-x-0 bottom-0 max-h-[78dvh] [@media(max-height:500px)]:max-h-[92dvh] rounded-t-2xl pb-[env(safe-area-inset-bottom)]' : 'animate-entra rounded-xl', className)}>
      <div className="flex min-h-0 flex-1 flex-col">{children}</div>
    </div>
  )
  return createPortal(folha ? <><div className="fixed inset-0 z-40 bg-fundo/70" aria-hidden />{quadro}</> : quadro, document.body)
}
