// Enquanto a pessoa marca, mira ou move a imagem, o teclado é dela: nada de tocar, dividir ou apagar por baixo.
import { useEffect, useRef } from 'react'
import type { RefObject } from 'react'

/** `fundo`: onde ela mexe; `foco`: quem recebe as teclas; os botões ficam em [data-barra-marcar]. Esc = `sair`. */
export function useTeclasPresas(fundo: RefObject<HTMLElement>, foco: RefObject<HTMLElement>, sair: () => void) {
  const saida = useRef(sair)
  saida.current = sair
  useEffect(() => {
    const antes = document.activeElement as HTMLElement | null
    foco.current?.focus({ preventScroll: true })
    return () => { if (antes?.isConnected) antes.focus({ preventScroll: true }) }
  }, [foco])
  useEffect(() => {
    const f = (e: KeyboardEvent) => {
      if (document.querySelector('[role="dialog"][aria-modal="true"]')) return
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); saida.current(); return }
      const dentro = fundo.current?.contains(e.target as Node) || (e.target as HTMLElement).closest?.('[data-barra-marcar]')
      if (!dentro && e.key !== 'Tab') { e.stopPropagation(); if (e.key !== ' ' && !e.ctrlKey) foco.current?.focus({ preventScroll: true }) }
    }
    window.addEventListener('keydown', f, true)
    return () => window.removeEventListener('keydown', f, true)
  }, [fundo, foco])
}
export const TECLAS: Record<string, [number, number]> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }
export const prender = (v: number, a: number, b: number) => Math.min(Math.max(v, a), b)
