// Ouvir uma opção antes de escolher: a fala toca no vídeo; meme e som tocam o próprio arquivo. Uma coisa por vez.
import { useCallback, useEffect, useRef, useState } from 'react'
import type { OpcaoChat } from '../../../api/tiposDestaq'
import { finalMaisPerto } from '../../../lib/destaq/edl.ts'
import { useEditor } from '../editor'

let pararOutro: (() => void) | null = null

export function useTocador() {
  const { edl, relogio } = useEditor()
  const [tocando, setTocando] = useState<string | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const parar = useRef<() => void>(() => {})
  useEffect(() => () => parar.current(), [])
  const alternar = useCallback((o: OpcaoChat) => {
    if (tocando === o.id) { parar.current(); return }
    pararOutro?.()
    setErro(null)
    let solto = false
    const limpar: (() => void)[] = []
    const fim = () => {
      if (solto) return
      solto = true
      limpar.forEach((f) => f())
      if (pararOutro === fim) pararOutro = null
      setTocando((x) => (x === o.id ? null : x))
    }
    if (o.url) {
      relogio.pausar()
      // o vídeo curto toca no próprio cartão (tag <video>)
      if (o.midia !== 'video') {
        const a = new Audio(o.url)
        a.onended = fim
        a.onerror = () => { setErro(o.id); fim() }
        limpar.push(() => { a.onerror = null; a.pause() })
        a.play().catch(() => { if (!solto) { setErro(o.id); fim() } })
      }
    } else if (o.video !== undefined && o.inicio !== undefined) {
      const de = finalMaisPerto(edl, o.video, o.inicio), ate = finalMaisPerto(edl, o.video, o.fim ?? o.inicio + 1) + 0.7
      let andou = false
      relogio.ir(Math.max(0, de - 1))
      limpar.push(relogio.assinar((t) => { if (t >= ate) { const longe = t > ate + 1.5; fim(); if (!longe) relogio.pausar() } }))
      limpar.push(relogio.assinarEstado((v) => { if (v) andou = true; else if (andou) fim() }))
      limpar.push(() => { if (relogio.tocando && relogio.t < ate) relogio.pausar() })
      relogio.tocar()
    }
    parar.current = fim
    pararOutro = fim
    setTocando(o.id)
  }, [tocando, edl, relogio])
  return { tocando, erro, alternar, parar: useCallback(() => parar.current(), []) }
}
