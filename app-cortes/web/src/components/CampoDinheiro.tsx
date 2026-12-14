import { useEffect, useState } from 'react'
import { cx } from '../lib/formato'

/** "1.234,50" → 1234.5 (aceita também "1234.50" e "R$ 300"). null quando vazio ou inválido. */
export function lerDinheiro(t: string): number | null {
  let s = t.replace(/[R$\s]/g, '')
  if (!s) return null
  if (/,\d{1,2}$/.test(s)) s = s.replace(/\./g, '').replace(',', '.')
  else if (/\.\d{3}(\.|$)/.test(s) && !/\.\d{1,2}$/.test(s)) s = s.replace(/\./g, '')
  else s = s.replace(/,/g, '')
  const n = Number(s)
  return Number.isFinite(n) && n >= 0 ? Math.round(n * 100) / 100 : null
}

/** 1234.5 → "1.234,50" (sem centavos quando é redondo: "30.000"). */
export function dinheiro(n: number | null | undefined, centavos: 'auto' | 'sempre' = 'auto'): string {
  if (n == null || !Number.isFinite(n)) return ''
  const redondo = Math.abs(n % 1) < 0.005
  return n.toLocaleString('pt-BR', { minimumFractionDigits: centavos === 'sempre' || !redondo ? 2 : 0, maximumFractionDigits: 2 })
}

/** Campo de valor em reais: mostra "R$", aceita vírgula ou ponto e formata ao sair do campo. */
export function CampoDinheiro({ id, valor, mudar, rotulo, placeholder = '0,00', grande, className, aoEnter, descrito }: {
  id: string
  valor: number | null
  mudar: (v: number | null) => void
  /** rótulo para leitor de tela quando não há <label> visível */
  rotulo?: string
  placeholder?: string
  grande?: boolean
  className?: string
  aoEnter?: () => void
  descrito?: string
}) {
  const [texto, setTexto] = useState(() => dinheiro(valor))
  const [focado, setFocado] = useState(false)
  // valor mudou de fora (outro canal, salvou): atualiza o texto quando não está digitando
  useEffect(() => { if (!focado) setTexto(dinheiro(valor)) }, [valor, focado])
  const invalido = texto.trim() !== '' && lerDinheiro(texto) === null
  return (
    <div className={cx('relative', className)}>
      <span className={cx('pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 font-medium text-texto3', grande ? 'text-[16px]' : 'text-[14px]')}>R$</span>
      <input id={id} inputMode="decimal" autoComplete="off" aria-label={rotulo} aria-invalid={invalido || undefined} aria-describedby={descrito}
        className={cx('campo num pl-10', grande && 'h-11 text-[18px] font-semibold', invalido && '!border-erro')}
        value={texto} placeholder={placeholder}
        onFocus={() => setFocado(true)}
        onChange={(e) => { setTexto(e.target.value); mudar(lerDinheiro(e.target.value)) }}
        onBlur={() => { setFocado(false); const n = lerDinheiro(texto); setTexto(n === null ? (texto.trim() ? texto : '') : dinheiro(n)) }}
        onKeyDown={(e) => { if (e.key === 'Enter' && aoEnter) { e.preventDefault(); aoEnter() } }} />
    </div>
  )
}
