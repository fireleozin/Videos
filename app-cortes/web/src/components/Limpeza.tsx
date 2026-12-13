import { useState } from 'react'
import { api } from '../api/client'
import { useApp } from '../lib/contexto'
import { gb } from '../lib/formato'
import { useToast } from './Toast'
import { useConfirmar } from './ui'

export const AVISO_ORIGINAIS_APAGADOS = 'Os vídeos originais deste lote já foram apagados para liberar espaço.'

/** "Liberar espaço agora": mostra quanto sai, pede confirmação e roda a limpeza. */
export function useLiberarEspaco(aoTerminar?: () => void) {
  const toast = useToast()
  const confirmar = useConfirmar()
  const { atualizarSistema } = useApp()
  const [limpando, setLimpando] = useState(false)

  async function liberar() {
    setLimpando(true)
    try {
      const prev = await api.limpeza()
      if (!prev.liberaria_gb || prev.liberaria_gb < 0.01) {
        toast.info('Nada para limpar agora. Os vídeos prontos nunca são apagados.')
        return
      }
      const ok = await confirmar({
        titulo: `Liberar ${gb(prev.liberaria_gb)}?`,
        texto: (
          <>
            Apaga os vídeos originais que o app baixou, juntou ou recebeu, e arquivos de trabalho que sobraram.
            Os vídeos prontos, as suas pastas do PC e as transcrições ficam.
            <span className="mt-2 block text-faixa">Lotes limpos não podem mais ser renderizados de novo.</span>
          </>
        ),
        confirmar: 'Liberar espaço',
        perigo: true,
      })
      if (!ok) return
      const r = await api.limpar()
      toast.ok(`${gb(r.liberado_gb)} liberados.`)
      atualizarSistema()
      aoTerminar?.()
    } catch (e) {
      toast.erro(e)
    } finally {
      setLimpando(false)
    }
  }
  return { liberar, limpando }
}
