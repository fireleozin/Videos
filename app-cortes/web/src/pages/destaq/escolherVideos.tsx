// "Escolher vídeos" do PC. A janela do Windows devolve o caminho e nada é copiado. App sem essa janela (404): usa o seletor
// do navegador, e aí o arquivo é copiado para a pasta do app.
import { useCallback, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { ErroApi } from '../../api/client'
import { apiDestaq } from '../../api/destaq'
import type { ArquivoEscolhido } from '../../api/tiposDestaq'

export const ACEITA_VIDEO = 'video/*,.mp4,.mov,.mkv,.webm,.m4v'
const ACEITA_MIDIA = `${ACEITA_VIDEO},image/*,audio/*`
export const ehVideo = (f: File) => /^video\//.test(f.type) || /\.(mp4|mov|mkv|webm|m4v)$/i.test(f.name)
let semJanela = false
/** escolher pelo botão copia o arquivo? (só em app sem a janela do Windows) */
export const escolherCopia = () => semJanela

export interface Escolha { doPc: ArquivoEscolhido[]; soltos: File[] }
export function useEscolherVideos(um = false, tipo: 'video' | 'midia' = 'video'): { escolher: () => Promise<Escolha>; abrindo: boolean; elemento: ReactNode } {
  const [abrindo, setAbrindo] = useState(false)
  const entrada = useRef<HTMLInputElement>(null)
  const resolver = useRef<((e: Escolha) => void) | null>(null)
  const fim = (soltos: File[]) => { resolver.current?.({ doPc: [], soltos }); resolver.current = null }

  const doNavegador = useCallback(() => new Promise<Escolha>((ok) => {
    resolver.current?.({ doPc: [], soltos: [] })
    resolver.current = ok
    entrada.current?.click()
  }), [])
  const escolher = useCallback(async () => {
    if (semJanela) return doNavegador()
    setAbrindo(true)
    try {
      return { doPc: (await apiDestaq.escolherVideos(um, tipo)).arquivos ?? [], soltos: [] }
    } catch (e) {
      if (!(e instanceof ErroApi) || ![404, 405, 501].includes(e.status)) throw e
      semJanela = true
      return await doNavegador()
    } finally { setAbrindo(false) }
  }, [doNavegador, um, tipo])

  const elemento = (
    <input ref={(el) => { (entrada as { current: HTMLInputElement | null }).current = el; if (el) el.oncancel = () => fim([]) }} type="file" accept={tipo === 'midia' ? ACEITA_MIDIA : ACEITA_VIDEO} multiple={!um} hidden
      data-escolher-videos onChange={(e) => { fim([...(e.target.files ?? [])]); e.target.value = '' }} />
  )
  return { escolher, abrindo, elemento }
}
