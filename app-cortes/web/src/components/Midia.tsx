import { forwardRef, useEffect, useState } from 'react'
import type { VideoHTMLAttributes } from 'react'
import { Film } from 'lucide-react'
import { cx } from '../lib/formato'

/** Imagem com espaço reservado quando não há arquivo ou ele não carrega. */
export function Miniatura({ src, alt = '', className, vertical }: { src?: string | null; alt?: string; className?: string; vertical?: boolean }) {
  const [falhou, setFalhou] = useState(false)
  useEffect(() => setFalhou(false), [src])
  if (!src || falhou) return <SemMidia className={className} vertical={vertical} />
  return <img src={src} alt={alt} loading="lazy" onError={() => setFalhou(true)} className={cx('object-cover', className)} />
}

export function SemMidia({ className, texto, vertical }: { className?: string; texto?: string; vertical?: boolean }) {
  return (
    <div className={cx('flex flex-col items-center justify-center gap-2 bg-painel2 text-texto3', className)}
      style={{ backgroundImage: 'repeating-linear-gradient(135deg,rgb(var(--trama) / var(--trama-a)) 0 10px,transparent 10px 20px)' }}>
      <Film className={vertical ? 'h-6 w-6' : 'h-7 w-7'} strokeWidth={1.5} />
      {texto && <span className="px-3 text-center text-[12px] leading-4">{texto}</span>}
    </div>
  )
}

type PropsVideo = Omit<VideoHTMLAttributes<HTMLVideoElement>, 'src' | 'poster'> & { src?: string | null; poster?: string | null; textoSem?: string }

/** <video> que mostra um quadro de espera quando o arquivo ainda não existe ou falha. */
export const Video = forwardRef<HTMLVideoElement, PropsVideo>(function Video({ src, poster, className, textoSem, ...p }, ref) {
  const [falhou, setFalhou] = useState(false)
  useEffect(() => setFalhou(false), [src])
  if (!src || falhou) {
    if (poster) return (
      <div className={cx('relative overflow-hidden bg-black', className)}>
        <img src={poster} alt="" className="h-full w-full object-cover opacity-80" />
        {textoSem && <span className="pointer-events-none absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/80 to-transparent px-3 pb-2 pt-6 text-center text-[12px] text-white/80">{textoSem}</span>}
      </div>
    )
    return <SemMidia className={className} texto={textoSem === '' ? undefined : textoSem ?? 'Vídeo indisponível'} />
  }
  return (
    <video ref={ref} src={src} poster={poster ?? undefined} preload="metadata" playsInline
      onError={() => setFalhou(true)} className={cx('bg-black object-contain', className)} {...p} />
  )
})
