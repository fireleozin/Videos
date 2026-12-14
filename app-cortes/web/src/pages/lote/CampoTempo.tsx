import { useEffect, useState } from 'react'
import { cx, lerTempo, mmss } from '../../lib/formato'

/** Entrada de tempo em mm:ss (aceita 1:12, 72, 1:12,5). Confirma ao sair do campo ou com Enter. */
export function CampoTempo({ valor, mudar, rotulo, min = 0, max }: { valor: number; mudar: (s: number) => void; rotulo: string; min?: number; max?: number }) {
  const [txt, setTxt] = useState(mmss(valor))
  const [ruim, setRuim] = useState(false)
  useEffect(() => setTxt(mmss(valor)), [valor])
  const confirmar = () => {
    const s = lerTempo(txt)
    if (s === null || s < min || (max !== undefined && s > max)) {
      setRuim(true)
      setTimeout(() => { setRuim(false); setTxt(mmss(valor)) }, 1200)
      return
    }
    setRuim(false)
    if (Math.abs(s - valor) > 0.05) mudar(s)
    else setTxt(mmss(valor))
  }
  return (
    <input aria-label={rotulo} value={txt} onChange={(e) => setTxt(e.target.value)} onBlur={confirmar}
      onKeyDown={(e) => e.key === 'Enter' && (e.target as HTMLInputElement).blur()}
      className={cx('num h-8 w-[72px] rounded-lg border bg-painel2 px-2 text-center text-[13px] outline-none focus:border-primario-borda',
        ruim ? 'border-erro text-erro' : 'border-contorno')} />
  )
}
