// Setas do teclado num grupo de opções (role="radiogroup"): ← → ↑ ↓ trocam a escolha e levam o foco junto.
import type React from 'react'

export function setasRadio<T>(e: React.KeyboardEvent, opcoes: T[], atual: T, mudar: (v: T) => void) {
  const d = e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1
    : e.key === 'Home' ? -Infinity : e.key === 'End' ? Infinity : 0
  if (!d || !opcoes.length) return
  e.preventDefault()
  const i = Math.max(0, opcoes.indexOf(atual))
  const n = d === -Infinity ? 0 : d === Infinity ? opcoes.length - 1 : (i + d + opcoes.length) % opcoes.length
  mudar(opcoes[n])
  // o botão escolhido recebe o foco (o grupo é o pai do botão que recebeu a tecla)
  const grupo = (e.currentTarget as HTMLElement).closest('[role="radiogroup"]')
  setTimeout(() => (grupo?.querySelectorAll<HTMLElement>('[role="radio"]')[n])?.focus(), 0)
}
