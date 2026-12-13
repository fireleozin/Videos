import { AlertCircle, Check, Loader2 } from 'lucide-react'
import type { EstadoSalvar } from './usePlano'

export function IndicadorSalvo({ estado, tentar }: { estado: EstadoSalvar; tentar: () => void }) {
  if (estado === 'erro')
    return <button onClick={tentar} className="flex items-center gap-1.5 text-[12px] text-vermelho hover:underline"><AlertCircle className="h-3.5 w-3.5" />Não salvou · tentar de novo</button>
  if (estado === 'salvando' || estado === 'pendente')
    return <span className="flex items-center gap-1.5 text-[12px] text-texto3"><Loader2 className="h-3.5 w-3.5 animate-spin" />Salvando…</span>
  return <span className="flex items-center gap-1.5 text-[12px] text-texto3"><Check className="h-3.5 w-3.5 text-verde" />Salvo</span>
}
