import { AlertCircle, Check, Loader2 } from 'lucide-react'
import type { EstadoSalvar } from './usePlano'

export function IndicadorSalvo({ estado, tentar }: { estado: EstadoSalvar; tentar: () => void }) {
  if (estado === 'erro')
    return <button onClick={tentar} className="flex items-center gap-1.5 text-[12px] text-erro hover:underline"><AlertCircle className="h-3.5 w-3.5" />Não salvou · tentar de novo</button>
  if (estado === 'salvando' || estado === 'pendente')
    return <span className="flex shrink-0 items-center gap-1.5 text-[12px] text-texto3" title="Salvando…"><Loader2 className="h-3.5 w-3.5 animate-spin" /><span className="max-[1439px]:sr-only">Salvando…</span></span>
  return <span className="flex shrink-0 items-center gap-1.5 text-[12px] text-texto3" title="Mudanças salvas"><Check className="h-3.5 w-3.5 text-sucesso" /><span className="max-[1439px]:sr-only">Salvo</span></span>
}
