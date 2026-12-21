import { forwardRef, useCallback, useEffect, useImperativeHandle, useMemo, useRef, useState } from 'react'
import { Pause, Play } from 'lucide-react'
import type { Trecho, VideoLote } from '../../../api/types'
import { urlMiniatura } from '../../../api/client'
import { cx, mmss } from '../../../lib/formato'
import { blocos, paraOrigem, totalDe } from './tempoCorte'

export interface ControlePlayer {
  /** vai para o segundo `tc` do corte */
  ir: (tc: number) => void
  /** toca de `de` até `ate` (tempo do corte) e para */
  tocar: (de?: number, ate?: number) => void
  pausar: () => void
}

/** Toca os trechos do corte em sequência, direto dos vídeos de origem (sem gerar nada). Os efeitos aparecem só na
 *  prévia; aqui é o "bruto", para achar o ponto certo. Sem arquivo (modo de demonstração) o tempo anda sozinho. */
export const PlayerCorte = forwardRef<ControlePlayer, {
  loteId: string
  videos: VideoLote[]
  trechos: Trecho[]
  tempo: number
  mudarTempo: (tc: number) => void
  className?: string
  /** algo por cima do vídeo (as caixas do desfoque) */
  sobre?: React.ReactNode
}>(function PlayerCorte({ loteId, videos, trechos, tempo, mudarTempo, className, sobre }, ref) {
  const bs = useMemo(() => blocos(trechos), [trechos])
  const total = totalDe(bs)
  const video = useRef<HTMLVideoElement>(null)
  const [tocando, setTocando] = useState(false)
  const pararEm = useRef<number | null>(null)
  const tempoRef = useRef(tempo)
  tempoRef.current = tempo
  const o = paraOrigem(bs, Math.min(tempo, Math.max(total - 0.01, 0)))
  const vid = videos.find((v) => v.id === o?.video)
  const url = vid?.url || null
  const [srcAtual, setSrcAtual] = useState<string | null>(url)
  const pendente = useRef<number | null>(null)       // segundo da origem a buscar quando o arquivo novo carregar

  // troca de arquivo quando o trecho é de outro vídeo
  useEffect(() => {
    if (url !== srcAtual) {
      pendente.current = o?.s ?? 0
      setSrcAtual(url)
    }
  }, [url]) // eslint-disable-line react-hooks/exhaustive-deps

  const irOrigem = useCallback((tc: number) => {
    const p = paraOrigem(bs, tc)
    const v = video.current
    if (!p || !v) return
    const u = videos.find((x) => x.id === p.video)?.url || null
    if (u && u === srcAtual && Math.abs(v.currentTime - p.s) > 0.08) v.currentTime = p.s
  }, [bs, videos, srcAtual])

  // o tempo andando: lê o vídeo a cada quadro, pula as emendas e para no fim
  useEffect(() => {
    if (!tocando) return
    let raf = 0
    let ultimo = performance.now()
    const passo = (agora: number) => {
      const dt = (agora - ultimo) / 1000
      ultimo = agora
      const v = video.current
      let tc = tempoRef.current
      const b = paraOrigem(bs, tc)
      if (!b) return
      const bloco = bs[b.k]
      if (srcAtual && v && !v.paused) {
        tc = bloco.t0 + (v.currentTime - bloco.inicio)
      } else if (!srcAtual) {
        tc += dt        // sem arquivo: o relógio anda sozinho
      }
      const fimBloco = bloco.t0 + bloco.dur
      if (pararEm.current != null && tc >= pararEm.current) {
        pararEm.current = null
        setTocando(false)
        v?.pause()
        mudarTempo(Math.min(tc, total))
        return
      }
      if (tc >= fimBloco - 0.02) {
        const prox = bs[b.k + 1]
        if (!prox) { setTocando(false); v?.pause(); mudarTempo(total); return }
        tc = prox.t0
        const u = videos.find((x) => x.id === prox.video)?.url || null
        if (v && u && u === srcAtual) v.currentTime = prox.inicio
      }
      mudarTempo(tc)
      raf = requestAnimationFrame(passo)
    }
    raf = requestAnimationFrame(passo)
    return () => cancelAnimationFrame(raf)
  }, [tocando, bs, srcAtual, videos, total, mudarTempo])

  useEffect(() => {
    const v = video.current
    if (!v || !srcAtual) return
    if (tocando) void v.play().catch(() => setTocando(false))
    else v.pause()
  }, [tocando, srcAtual])

  useImperativeHandle(ref, () => ({
    ir: (tc: number) => { mudarTempo(Math.max(0, Math.min(tc, total))); irOrigem(tc) },
    tocar: (de?: number, ate?: number) => {
      if (de !== undefined) { mudarTempo(Math.max(0, de)); irOrigem(de) }
      pararEm.current = ate ?? null
      setTocando(true)
    },
    pausar: () => setTocando(false),
  }), [irOrigem, mudarTempo, total])

  const poster = o ? (urlMiniatura(loteId, o.video, o.s) ?? vid?.miniatura_url ?? null) : null
  const nVideo = o ? videos.findIndex((v) => v.id === o.video) + 1 : 0

  return (
    <div className={cx('overflow-hidden rounded-xl border border-linha bg-painel', className)}>
      <div className="relative aspect-video w-full bg-black">
        {srcAtual ? (
          <video ref={video} key={srcAtual} src={srcAtual} preload="auto" playsInline poster={poster ?? undefined}
            className="h-full w-full object-contain"
            onLoadedMetadata={(e) => {
              const v = e.currentTarget
              const s = pendente.current ?? paraOrigem(bs, tempoRef.current)?.s ?? 0
              pendente.current = null
              v.currentTime = s
              if (tocando) void v.play().catch(() => setTocando(false))
            }} />
        ) : poster ? (
          <img src={poster} alt="" className="h-full w-full object-cover" />
        ) : null}
        {sobre}
        {trechos.length > 1 && (
          <span className="pointer-events-none absolute left-2 top-2 rounded bg-black/70 px-1.5 text-[12px] leading-[18px] text-white">
            Trecho {(o?.k ?? 0) + 1} de {trechos.length}{videos.length > 1 && nVideo ? ` · vídeo ${nVideo}` : ''}
          </span>
        )}
      </div>
      <div className="flex items-center gap-2 border-t border-linha bg-painel px-2 py-1.5">
        <button type="button" onClick={() => { pararEm.current = null; if (tempo >= total - 0.05) mudarTempo(0); setTocando((t) => !t) }}
          aria-label={tocando ? 'Pausar' : 'Tocar o corte'} title={tocando ? 'Pausar' : 'Tocar o corte (os trechos em sequência)'}
          className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-painel3 text-texto hover:bg-painel2">
          {tocando ? <Pause className="h-4 w-4" fill="currentColor" /> : <Play className="ml-0.5 h-4 w-4" fill="currentColor" />}
        </button>
        <input type="range" min={0} max={Math.max(total, 0.1)} step={0.05} value={Math.min(tempo, total)} aria-label="Posição no corte"
          onChange={(e) => { const t = Number(e.target.value); mudarTempo(t); irOrigem(t) }}
          className="h-6 min-w-0 flex-1 cursor-pointer accent-primario" />
        <span className="num shrink-0 text-[12px] text-texto2">{mmss(tempo)} / {mmss(total)}</span>
      </div>
    </div>
  )
})
