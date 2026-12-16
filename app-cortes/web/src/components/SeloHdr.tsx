// 1.6.2: selo "Cor do celular corrigida (HDR)" na revisão. O app sempre converte o HDR do celular para a cor normal
// (SDR) em todo render; o selo só avisa que isso aconteceu, para a pessoa não estranhar a diferença no player.
import { SunMedium } from 'lucide-react'
import type { VideoLote } from '../api/types'
import { Selo } from './ui'

export const TEXTO_HDR = 'O vídeo do celular estava em HDR; o app converteu para a cor certa. No vídeo pronto a cor fica igual em qualquer celular.'

/** Algum dos vídeos usados estava em HDR. */
export function usaHdr(videos: VideoLote[] | undefined, ids: string[]): boolean {
  const set = new Set(ids)
  return !!videos?.some((v) => v.hdr && set.has(v.id))
}

export function SeloHdr({ className }: { className?: string }) {
  return <Selo icone={SunMedium} titulo={TEXTO_HDR} className={className}>Cor do celular corrigida (HDR)</Selo>
}
