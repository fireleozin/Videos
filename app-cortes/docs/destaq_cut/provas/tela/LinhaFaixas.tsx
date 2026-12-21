// Prototipo de medida da linha do tempo propria (Destaq Cut). So para medir; nao e o componente final.
import { memo, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import type { FaixaId, Item, Palavra } from './dados'
import type { Relogio } from './relogio'

const FAIXAS: { id: FaixaId; nome: string; h: number }[] = [
  { id: 'video', nome: 'Vídeo', h: 44 }, { id: 'legenda', nome: 'Legenda', h: 24 }, { id: 'texto', nome: 'Textos', h: 26 },
  { id: 'efeito', nome: 'Efeitos', h: 26 }, { id: 'midia', nome: 'Memes e sons', h: 26 }, { id: 'musica', nome: 'Música', h: 22 },
]
const ROT = 96
const GRUDA_PX = 8
const BLOCO = 512

/** indice do primeiro valor >= x */
function busca(v: Float64Array, x: number) { let a = 0, b = v.length; while (a < b) { const m = (a + b) >> 1; if (v[m] < x) a = m + 1; else b = m } return a }
function grudar(v: Float64Array, x: number, tol: number) {
  const i = busca(v, x)
  let m = x, d = tol
  for (const k of [i - 1, i]) if (k >= 0 && k < v.length) { const e = Math.abs(v[k] - x); if (e <= d) { d = e; m = v[k] } }
  return m
}

const Peca = memo(function Peca({ it, pxs, escolhido, comecar, tecla }: {
  it: Item; pxs: number; escolhido: boolean; comecar: (e: React.PointerEvent, it: Item, modo: 'mover' | 'ini' | 'fim') => void
  tecla: (e: React.KeyboardEvent, it: Item) => void
}) {
  ;(window as any).__renders = ((window as any).__renders ?? 0) + 1
  const w = Math.max((it.fim - it.ini) * pxs, 6)
  return (
    <div role="button" tabIndex={escolhido ? 0 : -1} data-id={it.id} aria-pressed={escolhido}
      aria-label={`${it.rotulo}, de ${it.ini.toFixed(1)} a ${it.fim.toFixed(1)} s`}
      onPointerDown={(e) => comecar(e, it, 'mover')} onKeyDown={(e) => tecla(e, it)}
      className={`peca f-${it.faixa}${escolhido ? ' sel' : ''}`} style={{ left: it.ini * pxs, width: w }}>
      <span className="alca" onPointerDown={(e) => { e.stopPropagation(); comecar(e, it, 'ini') }} />
      <span className="rot">{it.rotulo}</span>
      <span className="alca d" onPointerDown={(e) => { e.stopPropagation(); comecar(e, it, 'fim') }} />
    </div>
  )
})

export function LinhaFaixas({ itens, palavras, dur, pxs, relogio, mudar }: {
  itens: Item[]; palavras: Palavra[]; dur: number; pxs: number; relogio: Relogio
  mudar: (id: string, ini: number, fim: number) => void
}) {
  const rol = useRef<HTMLDivElement>(null)
  const cPal = useRef<HTMLCanvasElement>(null)
  const cReg = useRef<HTMLCanvasElement>(null)
  const agulha = useRef<HTMLDivElement>(null)
  const guia = useRef<HTMLDivElement>(null)
  const [larg, setLarg] = useState(1000)
  const [bloco, setBloco] = useState(0)
  const [sel, setSel] = useState<string | null>(null)
  const pos = useRef({ x: 0, pedido: 0 })
  const largTotal = dur * pxs

  const pontos = useMemo(() => {
    const v: number[] = [0, dur]
    for (const p of palavras) v.push(p.ini, p.fim)
    for (const i of itens) v.push(i.ini, i.fim)
    return Float64Array.from(v).sort()
  }, [palavras, itens, dur])
  const inis = useMemo(() => Float64Array.from(palavras, (p) => p.ini), [palavras])

  const desenhar = useCallback(() => {
    pos.current.pedido = 0
    const x0 = pos.current.x
    const dpr = devicePixelRatio || 1
    const est = getComputedStyle(document.documentElement)
    const c1 = cPal.current!, c2 = cReg.current!
    for (const [c, h] of [[c1, 24], [c2, 20]] as const) {
      if (c.width !== Math.round(larg * dpr)) { c.width = Math.round(larg * dpr); c.height = Math.round(h * dpr) }
    }
    const g = c1.getContext('2d')!
    g.setTransform(dpr, 0, 0, dpr, 0, 0)
    g.clearRect(0, 0, larg, 24)
    g.font = '11px Inter, sans-serif'
    g.textBaseline = 'middle'
    const t0 = x0 / pxs, t1 = (x0 + larg) / pxs
    const fala = est.getPropertyValue('--fala') || '#4a4f5a'
    for (let i = Math.max(0, busca(inis, t0) - 1); i < palavras.length && palavras[i].ini < t1; i++) {
      const p = palavras[i]
      const x = p.ini * pxs - x0, w = Math.max((p.fim - p.ini) * pxs - 1, 1)
      g.fillStyle = fala
      g.fillRect(x, 3, w, 18)
      if (w > 18) { g.fillStyle = '#e8e6e3'; g.save(); g.beginPath(); g.rect(x, 0, w, 24); g.clip(); g.fillText(p.w, x + 3, 12.5); g.restore() }
    }
    const r = c2.getContext('2d')!
    r.setTransform(dpr, 0, 0, dpr, 0, 0)
    r.clearRect(0, 0, larg, 20)
    r.font = '11px Inter, sans-serif'
    r.fillStyle = '#9a9aa2'
    const passo = [0.5, 1, 2, 5, 10, 15, 30, 60, 120].find((s) => s * pxs >= 64) ?? 300
    for (let t = Math.floor(t0 / passo) * passo; t <= t1; t += passo) {
      const x = t * pxs - x0
      r.fillRect(x, 13, 1, 7)
      r.fillText(`${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`, x + 3, 10)
    }
  }, [inis, palavras, pxs, larg])

  const pedir = useCallback(() => { if (!pos.current.pedido) pos.current.pedido = requestAnimationFrame(desenhar) }, [desenhar])
  useLayoutEffect(() => {
    const el = rol.current!
    const ob = new ResizeObserver(() => setLarg(el.clientWidth))
    ob.observe(el)
    setLarg(el.clientWidth)
    return () => ob.disconnect()
  }, [])
  useLayoutEffect(() => { desenhar() }, [desenhar])
  useEffect(() => relogio.assinar((t) => { agulha.current!.style.transform = `translateX(${t * pxs}px)` }), [relogio, pxs])

  const aoRolar = () => {
    const x = rol.current!.scrollLeft
    pos.current.x = x
    pedir()
    const b = Math.floor(x / BLOCO)
    if (b !== bloco) setBloco(b)
  }

  const lista = useRef({ itens, pontos, pxs, dur, mudar })
  lista.current = { itens, pontos, pxs, dur, mudar }
  const comecar = useCallback((e: React.PointerEvent, it: Item, modo: 'mover' | 'ini' | 'fim') => {
    const el = (e.currentTarget as HTMLElement).closest('.peca') as HTMLElement
    const x0 = e.clientX, r0 = rol.current!.scrollLeft
    // dedo: o 1o toque so escolhe (e o gesto continua rolando a linha); so o item ja escolhido arrasta
    if (e.pointerType === 'touch' && !el.classList.contains('sel')) {
      const some = () => { el.removeEventListener('pointerup', sobe); el.removeEventListener('pointercancel', some) }
      const sobe = (ev: PointerEvent) => { some(); if (Math.abs(ev.clientX - x0) < 8) setSel(it.id) }
      el.addEventListener('pointerup', sobe); el.addEventListener('pointercancel', some)
      return
    }
    el.setPointerCapture(e.pointerId)
    setSel(it.id)
    let ini = it.ini, fim = it.fim
    const mover = (ev: PointerEvent) => {
      const { pontos: p, pxs: z, dur: d } = lista.current
      const dt = (ev.clientX - x0 + rol.current!.scrollLeft - r0) / z
      const tol = ev.altKey ? 0 : GRUDA_PX / z
      if (modo === 'mover') {
        const tam = it.fim - it.ini
        const a = grudar(p, it.ini + dt, tol), b = grudar(p, it.fim + dt, tol)
        ini = Math.min(Math.max(Math.abs(a - it.ini - dt) <= Math.abs(b - it.fim - dt) || b === it.fim + dt ? a : b - tam, 0), d - tam)
        fim = ini + tam
        el.style.transform = `translateX(${(ini - it.ini) * z}px)`
      } else if (modo === 'fim') {
        fim = Math.min(Math.max(grudar(p, it.fim + dt, tol), it.ini + 0.1), d)
        el.style.width = `${(fim - it.ini) * z}px`
      } else {
        ini = Math.max(Math.min(grudar(p, it.ini + dt, tol), it.fim - 0.1), 0)
        el.style.transform = `translateX(${(ini - it.ini) * z}px)`
        el.style.width = `${(it.fim - ini) * z}px`
      }
      guia.current!.style.transform = `translateX(${ini * z}px)`
      guia.current!.style.opacity = '1'
    }
    const soltar = () => {
      el.removeEventListener('pointermove', mover); el.removeEventListener('pointerup', soltar); el.removeEventListener('pointercancel', soltar)
      el.style.transform = ''; guia.current!.style.opacity = '0'
      if (ini !== it.ini || fim !== it.fim) lista.current.mudar(it.id, ini, fim)
    }
    el.addEventListener('pointermove', mover); el.addEventListener('pointerup', soltar); el.addEventListener('pointercancel', soltar)
  }, [])
  const tecla = useCallback((e: React.KeyboardEvent, it: Item) => {
    if (e.altKey && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) {
      e.preventDefault()
      const d = (e.key === 'ArrowLeft' ? -1 : 1) * (e.shiftKey ? 1 : 0.1)
      lista.current.mudar(it.id, Math.max(0, it.ini + d), Math.max(0, it.ini + d) + it.fim - it.ini)
    }
  }, [])

  const t0 = (bloco * BLOCO - BLOCO) / pxs, t1 = (bloco * BLOCO + larg + 2 * BLOCO) / pxs
  const porFaixa = useMemo(() => {
    const m: Record<string, Item[]> = {}
    for (const f of FAIXAS) m[f.id] = []
    for (const i of itens) if (i.fim >= t0 && i.ini <= t1) m[i.faixa].push(i)
    return m
  }, [itens, t0, t1])

  return (
    <div className="linha">
      <div className="rotulos" style={{ width: ROT }}>
        <div style={{ height: 20 }} />
        {FAIXAS.map((f) => <div key={f.id} style={{ height: f.h }} className="rotulo">{f.nome}</div>)}
      </div>
      <div ref={rol} className="rolagem" onScroll={aoRolar} data-rolagem>
        <div style={{ width: largTotal, position: 'relative' }}>
          <canvas ref={cReg} style={{ position: 'sticky', left: 0, width: larg, height: 20, display: 'block' }} />
          {FAIXAS.map((f) => (
            <div key={f.id} className="faixa" style={{ height: f.h }}>
              {f.id === 'legenda'
                ? <canvas ref={cPal} style={{ position: 'sticky', left: 0, width: larg, height: 24, display: 'block' }} />
                : porFaixa[f.id].map((it) => <Peca key={it.id} it={it} pxs={pxs} escolhido={sel === it.id} comecar={comecar} tecla={tecla} />)}
            </div>
          ))}
          <div ref={agulha} className="agulha" />
          <div ref={guia} className="guia" style={{ opacity: 0 }} />
        </div>
      </div>
    </div>
  )
}
