// Painel pequeno que abre embaixo de um botão (proteções, gerar). Fica por cima de tudo e nunca sai da janela.
import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import type { ReactNode, RefObject } from 'react'
import { createPortal } from 'react-dom'

export function Balao({ ancora, fechar, rotulo, largura = 340, children }:
  { ancora: RefObject<HTMLElement>; fechar: () => void; rotulo: string; largura?: number; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null)
  const [lugar, setLugar] = useState<{ left: number; top: number; width: number; maxHeight: number } | null>(null)
  const f = useRef(fechar)
  f.current = fechar

  useLayoutEffect(() => {
    const medir = () => {
      const r = ancora.current?.getBoundingClientRect()
      if (!r) return
      const L = document.documentElement.clientWidth, A = window.innerHeight
      const width = Math.min(largura, L - 16)
      const left = Math.max(8, Math.min(r.right - width, L - width - 8))
      // sem lugar embaixo (botão no meio da tela baixa): sobe
      const alto = Math.min(ref.current?.scrollHeight ?? 0, A - 16)
      const top = r.bottom + 6 + alto <= A - 8 ? r.bottom + 6 : Math.max(8, A - 8 - alto)
      setLugar({ left, top, width, maxHeight: A - top - 8 })
    }
    medir()
    window.addEventListener('resize', medir)
    const o = new ResizeObserver(medir)
    if (ref.current?.firstElementChild) o.observe(ref.current.firstElementChild)
    return () => { window.removeEventListener('resize', medir); o.disconnect() }
  }, [ancora, largura])

  useEffect(() => {
    const botao = ancora.current
    ref.current?.focus({ preventScroll: true })
    const fora = (e: Event) => { const t = e.target as Node; if (!ref.current?.contains(t) && !botao?.contains(t)) f.current() }
    // na captura: o Esc fecha só o painel, não solta o item escolhido
    const esc = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || document.querySelector('[role="dialog"][aria-modal="true"]')) return
      e.stopPropagation(); f.current(); botao?.focus({ preventScroll: true })
    }
    document.addEventListener('pointerdown', fora)
    window.addEventListener('keydown', esc, true)
    return () => { document.removeEventListener('pointerdown', fora); window.removeEventListener('keydown', esc, true) }
  }, [ancora])

  return createPortal(
    <div ref={ref} role="dialog" aria-label={rotulo} tabIndex={-1} style={lugar ?? { left: 0, top: 0, width: largura, visibility: 'hidden' }}
      className="fixed z-40 animate-entra overflow-y-auto rounded-xl border border-linha2 bg-painel shadow-flutua outline-none">
      <div className="p-4">{children}</div>
    </div>, document.body)
}
