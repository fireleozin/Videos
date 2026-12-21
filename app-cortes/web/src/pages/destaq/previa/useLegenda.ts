// O .ass que o app montou para esta versão do projeto. Busca de novo a cada mudança confirmada e quando a fala avança.
import { useCallback, useEffect, useRef, useState } from 'react'
import { apiDestaq } from '../../../api/destaq'
import type { Fala } from '../../../api/tiposDestaq'

export function useLegenda(id: string, rev: number, fala: Fala | null, pendentes: number): { ass: string; trocarAqui: (ass: string) => void } {
  const [ass, setAss] = useState('')
  const mexido = useRef(-1)
  const [vez, setVez] = useState(0)
  const agora = useRef(rev)
  agora.current = rev
  useEffect(() => {
    let vivo = true, tempo: ReturnType<typeof setTimeout>
    const buscar = (vez: number) => {
      apiDestaq.legenda(id, rev).then((x) => { if (vivo && mexido.current !== rev) setAss(x) })
        .catch(() => { if (vivo) tempo = setTimeout(() => buscar(vez + 1), Math.min(8000, 1500 * (vez + 1))) })
    }
    tempo = setTimeout(() => buscar(0), 90)      // setas seguidas: uma busca só
    return () => { vivo = false; clearTimeout(tempo) }
  }, [id, rev, fala, vez])
  // o app recusou o que foi arrastado: a versão não mudou, e a legenda volta ao que era
  useEffect(() => { if (!pendentes && mexido.current === agora.current) { mexido.current = -1; setVez((v) => v + 1) } }, [pendentes])
  /** soltou um texto arrastado: mostra já no lugar novo, até a versão do app chegar */
  const trocarAqui = useCallback((x: string) => { mexido.current = agora.current; setAss(x) }, [])
  return { ass, trocarAqui }
}
