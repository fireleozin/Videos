// No celular: o vídeo inteiro numa tira curta. Arrastar leva a agulha; tocar abre a linha do tempo de verdade.
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { ChevronUp } from 'lucide-react'
import { cortados, pedacosFinais } from '../../lib/destaq/edl.ts'
import { cx } from '../../lib/formato'
import { Colocar } from './Colocar'
import { useEditor } from './editor'
import { mmssd } from './nomes'
import { arrastar } from './linha/arrasto'
import { BotaoNome } from './linha/BotaoNome'
import { desenharTira, pincel, useCores, useTiras } from './linha/desenho'
import { blocos as blocosDe, janela, prender } from './linha/tempo'

const ALT = 40, MARCAS = 8

export function MiniLinha({ alternar }: { alternar: () => void }) {
  const { edl, relogio, preparo, projeto } = useEditor()
  const cor = useCores(), tiras = useTiras(preparo)
  const caixa = useRef<HTMLDivElement>(null), canvas = useRef<HTMLCanvasElement>(null), agulha = useRef<HTMLDivElement>(null)
  const [larg, setLarg] = useState(0)
  const pedacos = useMemo(() => pedacosFinais(edl), [edl])
  const blocos = useMemo(() => blocosDe(pedacos), [pedacos])
  const total = Math.max(edl.total_final, 0.1), pxs = larg / total
  useLayoutEffect(() => {
    const el = caixa.current!, medir = () => setLarg(el.clientWidth)
    const o = new ResizeObserver(medir)
    o.observe(el); medir()
    return () => o.disconnect()
  }, [])
  useLayoutEffect(() => {
    const g = larg > 0 ? pincel(canvas.current, larg, ALT + MARCAS) : null
    if (!g) return
    desenharTira(g, { blocos, pedacos, tiras, x0: 0, larg, alt: ALT, pxs, cor })
    g.fillStyle = cor('tl-fundo')
    for (const b of blocos.slice(1)) g.fillRect(b.a * pxs - 1, 0, 2, ALT)
    g.fillStyle = cor('texto')
    for (const c of cortados(projeto, edl)) { const x = prender(c.final * pxs, 4, larg - 4); g.beginPath(); g.moveTo(x - 4, ALT); g.lineTo(x + 4, ALT); g.lineTo(x, ALT - 6); g.fill() }
    // um risquinho da cor da faixa para cada coisa posta
    const risco = (nome: string, j: [number, number] | null) => { if (j) { g.fillStyle = cor(nome); g.fillRect(j[0] * pxs, ALT + 3, Math.max((j[1] - j[0]) * pxs, 3), 4) } }
    for (const m of projeto.musicas) risco('tl-musica', janela(edl, pedacos, m))
    for (const i of projeto.itens) if (i.ligado) risco(i.faixa === 'texto' ? 'tl-texto' : i.faixa === 'efeito' ? 'tl-efeito' : 'tl-meme', janela(edl, pedacos, i))
    for (const d of projeto.desfoques) risco('tl-efeito', janela(edl, pedacos, d))
  }, [larg, blocos, pedacos, tiras, pxs, cor, projeto, edl])
  useEffect(() => {
    let antes = 0
    return relogio.assinar((t) => {
      if (agulha.current) agulha.current.style.transform = `translate3d(${t * pxs}px,0,0)`
      if (caixa.current && Math.abs(t - antes) >= 1) { antes = t; caixa.current.setAttribute('aria-valuenow', String(Math.round(t))); caixa.current.setAttribute('aria-valuetext', mmssd(t)) }
    })
  }, [relogio, pxs])
  const ir = (x: number) => relogio.ir(((x - caixa.current!.getBoundingClientRect().left) / Math.max(larg, 1)) * edl.total_final)
  return (
    <div className="flex h-[72px] shrink-0 items-center gap-1.5 border-t border-linha bg-tl-fundo pl-3 pr-1.5">
      <div ref={caixa} role="slider" tabIndex={0} aria-label="Ponto do vídeo" aria-valuemin={0} aria-valuemax={Math.round(edl.total_final)} aria-valuenow={0} aria-valuetext="0:00,0"
        className="relative flex h-full min-w-0 flex-1 cursor-pointer touch-none select-none items-center"
        onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); alternar() } }}
        onPointerDown={(e) => {
          if (e.button !== 0) return
          arrastar(e.nativeEvent, { area: caixa.current!, rolado: () => 0, limiar: 6, comecou: () => relogio.pausar(), mover: (_d, p) => ir(p.x), soltar: () => {}, clicou: alternar })
        }}>
        <canvas ref={canvas} aria-hidden className="block rounded-md" />
        <div ref={agulha} aria-hidden className="pointer-events-none absolute inset-y-2 left-0"><span className={cx('absolute inset-y-0 -left-[1.5px] w-[3px] rounded-full bg-texto shadow-[0_0_0_1px_rgb(var(--tl-fundo)/.7)]')} /></div>
      </div>
      <Colocar />
      <BotaoNome icone={ChevronUp} nome="Editar" aria-label="Editar: abrir a linha do tempo" aria-expanded={false} onClick={alternar} />
    </div>
  )
}
