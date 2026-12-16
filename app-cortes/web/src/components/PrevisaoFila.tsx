// 1.6.2: quando a fila da noite termina ("termina por volta das 4h"), com o aviso se não cabe antes das 7h.
// Usa o tempo medido neste PC (dados/tempos.jsonl); sem histórico, a estimativa aproximada.
import { Clock } from 'lucide-react'
import { MOCK, pedirAoApp } from '../api/client'
import { useDados } from '../lib/hooks'
import { cx } from '../lib/formato'

export interface PrevisaoDaFila { termina: string | null; segundos: number; cabe: boolean; limite: string; aprendido: boolean }

const ver = () => (MOCK ? Promise.resolve<PrevisaoDaFila>({ termina: '04:10', segundos: 11400, cabe: true, limite: '07:00', aprendido: false })
  : pedirAoApp<PrevisaoDaFila>('GET', '/api/fila/previsao'))

/** "Termina por volta das 4h10" (some com a fila vazia). `chave` muda quando a fila muda. */
export function PrevisaoFila({ chave, className }: { chave: string; className?: string }) {
  const { dados: p } = useDados(ver, [chave], 60000)
  if (!p?.termina) return null
  const [h, m] = p.termina.split(':')
  const hora = `${Number(h)}h${m === '00' ? '' : m}`
  return (
    <p className={cx('flex items-center gap-1.5 text-[12px]', p.cabe ? 'text-texto2' : 'text-atencao', className)} role="status"
      title={p.aprendido ? 'Pelo tempo que os últimos lotes levaram neste PC' : 'Estimativa aproximada (o app aprende com os próximos lotes)'}>
      <Clock className="h-3.5 w-3.5 shrink-0" aria-hidden />
      {p.cabe ? `Termina por volta das ${hora}${p.aprendido ? '' : ' (aproximado)'}.`
        : `Não cabe antes das ${Number(p.limite.split(':')[0])}h: termina por volta das ${hora}. Tire um lote ou comece agora.`}
    </p>
  )
}
