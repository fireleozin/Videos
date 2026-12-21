import { useCallback, useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { Undo2, X } from 'lucide-react'

interface Pedido { id: number; texto: string; desfazer: () => void }
let seq = 0

/** Aviso com "Desfazer" por 6 segundos, no rodapé da tela (acima da barra fixa).
 *  Uso: const d = useToastDesfazer(); d.mostrar('Repetição devolvida', () => …); e renderize {d.elemento}. */
export function useToastDesfazer(duracaoMs = 6000) {
  const [pedido, setPedido] = useState<Pedido | null>(null)
  const relogio = useRef<ReturnType<typeof setTimeout>>()
  const fechar = useCallback(() => { clearTimeout(relogio.current); setPedido(null) }, [])
  const mostrar = useCallback((texto: string, desfazer: () => void) => {
    clearTimeout(relogio.current)
    setPedido({ id: ++seq, texto, desfazer })
    relogio.current = setTimeout(() => setPedido(null), duracaoMs)
  }, [duracaoMs])
  useEffect(() => () => clearTimeout(relogio.current), [])
  const elemento = pedido ? <ToastDesfazer key={pedido.id} texto={pedido.texto} duracaoMs={duracaoMs}
    aoDesfazer={() => { pedido.desfazer(); fechar() }} aoFechar={fechar} /> : null
  return { mostrar, fechar, elemento }
}

export function ToastDesfazer({ texto, aoDesfazer, aoFechar, duracaoMs = 6000 }:
  { texto: string; aoDesfazer: () => void; aoFechar: () => void; duracaoMs?: number }) {
  return createPortal(
    <div role="status" aria-live="polite"
      className="fixed bottom-[100px] left-1/2 z-[60] flex w-[min(460px,calc(100vw-48px))] -translate-x-1/2 animate-entra items-center gap-3 overflow-hidden rounded-xl border border-linha2 bg-painel2 py-2 pl-4 pr-2 shadow-flutua">
      <span className="min-w-0 flex-1 text-[13px] leading-5 text-texto">{texto}</span>
      <button type="button" onClick={aoDesfazer}
        className="inline-flex h-8 shrink-0 items-center gap-1.5 rounded-lg px-2.5 text-[13px] font-semibold text-primario-claro hover:bg-painel3">
        <Undo2 className="h-4 w-4" />Desfazer
      </button>
      <button type="button" aria-label="Fechar aviso" onClick={aoFechar} className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-texto3 hover:bg-painel3 hover:text-texto">
        <X className="h-4 w-4" />
      </button>
      {/* tempo que falta para o "Desfazer" sumir */}
      <span aria-hidden className="absolute inset-x-0 bottom-0 h-[2px] origin-left bg-primario-contorno/60"
        style={{ animation: `encolher ${duracaoMs}ms linear forwards` }} />
    </div>,
    document.body,
  )
}
