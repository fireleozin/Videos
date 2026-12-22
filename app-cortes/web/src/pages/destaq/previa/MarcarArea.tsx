// Marcar no vídeo a parte a borrar: uma caixa que se arrasta, com um puxador em cada canto. Arrastar fora dela desenha outra.
// Quem pede dispara o evento 'destaq:marcar-area'; com `detail.pronto` a área volta para quem pediu; sem ele, o borrão entra no
// projeto no ponto da agulha.
import { useCallback, useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { Check, X } from 'lucide-react'
import { useToast } from '../../../components/Toast'
import { Botao } from '../../../components/ui'
import { cx } from '../../../lib/formato'
import { useEditor } from '../editor'

export interface Area { x: number; y: number; w: number; h: number }
export interface PedidoDeArea { pronto?: (a: Area) => void; rotulo?: string }
/** s: quanto dura o borrão que a pessoa acabou de marcar (ela estica nos ajustes) */
const DURA = 3
const MENOR = 0.04
const COMECO: Area = { x: 0.3, y: 0.36, w: 0.4, h: 0.22 }
const prender = (v: number, a: number, b: number) => Math.min(Math.max(v, a), b)
const r3 = (v: number) => Math.round(v * 1000) / 1000
/** dentro do quadro e com um tamanho que dá para pegar */
function caber(a: Area): Area {
  const w = prender(a.w, MENOR, 1), h = prender(a.h, MENOR, 1)
  return { x: prender(a.x, 0, 1 - w), y: prender(a.y, 0, 1 - h), w, h }
}
const entre = (x0: number, y0: number, x1: number, y1: number): Area => ({ x: Math.min(x0, x1), y: Math.min(y0, y1), w: Math.abs(x1 - x0), h: Math.abs(y1 - y0) })

/** Ouve o pedido de marcar e, se quem pediu não quis a área, põe o borrão no projeto. */
export function useMarcar() {
  const { relogio, agulha, projeto, mandar, escolher, pendentes, momento, fecharMomento } = useEditor()
  const toast = useToast()
  const [pedido, setPedido] = useState<(PedidoDeArea & { rotulo: string }) | null>(null)
  const agora = useRef({ momento, fecharMomento })
  agora.current = { momento, fecharMomento }
  useEffect(() => {
    const f = (e: Event) => {
      relogio.pausar()
      if (agora.current.momento) agora.current.fecharMomento()
      if (!agulha()) { toast.erro('Não há vídeo neste ponto. Vá até onde aparece o que você quer borrar.'); return }
      const d = (e as CustomEvent<PedidoDeArea | null>).detail
      setPedido({ rotulo: 'Cubra com a caixa o que quer borrar.', ...(d ?? {}) })
    }
    window.addEventListener('destaq:marcar-area', f)
    return () => window.removeEventListener('destaq:marcar-area', f)
  }, [relogio, agulha, toast])

  // o borrão nasce no app (só ele sabe onde a área fica no vídeo original): quando chega, já aparece escolhido
  const espera = useRef<{ antes: Set<string>; saiu: boolean } | null>(null)
  useEffect(() => {
    const x = espera.current
    if (!x) return
    const novo = projeto.desfoques.find((d) => !x.antes.has(d.id))
    if (novo) { espera.current = null; escolher({ tipo: 'desfoque', id: novo.id }) }
    else if (pendentes) x.saiu = true
    else if (x.saiu) espera.current = null      // o app recusou, e já disse por quê
  }, [projeto.desfoques, pendentes, escolher])

  const cancelar = useCallback(() => setPedido(null), [])
  const pronto = useCallback((a: Area) => {
    setPedido(null)
    if (pedido?.pronto) { pedido.pronto(a); return }
    const o = agulha()
    if (!o) return
    const dur = projeto.videos.find((v) => v.id === o.video)?.dur ?? o.s + DURA, inicio = prender(o.s, 0, Math.max(0, dur - 0.5))
    espera.current = { antes: new Set(projeto.desfoques.map((d) => d.id)), saiu: false }
    mandar([{ op: 'desfoque.inserir', video: o.video, inicio: r3(inicio), fim: r3(Math.min(dur, inicio + DURA)), motivo: 'outro', area_no_quadro: a }])
  }, [pedido, agulha, projeto.videos, projeto.desfoques, mandar])
  return { pedido, pronto, cancelar }
}

const CANTOS = [['x', 'y'], ['w', 'y'], ['x', 'h'], ['w', 'h']] as const
const TECLAS: Record<string, [number, number]> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }

interface Props { rotulo: string; pronto: (a: Area) => void; cancelar: () => void; /** onde ficam a frase e os botões (embaixo do vídeo) */ barra: HTMLElement | null }
export function MarcarArea({ rotulo, pronto, cancelar, barra }: Props) {
  const { largura } = useEditor()
  const celular = largura === 'celular'
  const [a, setA] = useState<Area>(COMECO)
  const fundo = useRef<HTMLDivElement>(null), caixa = useRef<HTMLDivElement>(null)
  const saida = useRef(cancelar)
  saida.current = cancelar
  useEffect(() => {
    const antes = document.activeElement as HTMLElement | null
    caixa.current?.focus({ preventScroll: true })
    return () => { if (antes?.isConnected) antes.focus({ preventScroll: true }) }
  }, [])
  useEffect(() => {
    // enquanto marca, as teclas são da caixa: nada de tocar, dividir ou apagar por baixo
    const f = (e: KeyboardEvent) => {
      if (document.querySelector('[role="dialog"][aria-modal="true"]')) return
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); saida.current(); return }
      const dentro = fundo.current?.contains(e.target as Node) || (e.target as HTMLElement).closest?.('[data-barra-marcar]')
      if (!dentro && e.key !== 'Tab') { e.stopPropagation(); if (e.key !== ' ' && !e.ctrlKey) caixa.current?.focus({ preventScroll: true }) }
    }
    window.addEventListener('keydown', f, true)
    return () => window.removeEventListener('keydown', f, true)
  }, [])

  const puxar = (e: React.PointerEvent<HTMLElement>, jeito: 'mover' | 'nova' | readonly [cx: string, cy: string]) => {
    if (e.button !== 0) return
    e.preventDefault(); e.stopPropagation()
    const el = e.currentTarget, q = fundo.current!.getBoundingClientRect(), x0 = (e.clientX - q.left) / q.width, y0 = (e.clientY - q.top) / q.height, era = a
    caixa.current?.focus({ preventScroll: true })
    el.setPointerCapture(e.pointerId)
    let comecou = false
    const mover = (v: PointerEvent) => {
      const x = (v.clientX - q.left) / q.width, y = (v.clientY - q.top) / q.height
      if (!comecou && Math.hypot(v.clientX - e.clientX, v.clientY - e.clientY) < 4) return
      comecou = true
      if (jeito === 'mover') { setA(caber({ ...era, x: era.x + x - x0, y: era.y + y - y0 })); return }
      // o canto que não está na mão fica parado
      const fx = jeito === 'nova' ? x0 : jeito[0] === 'x' ? era.x + era.w : era.x, fy = jeito === 'nova' ? y0 : jeito[1] === 'y' ? era.y + era.h : era.y
      const dx = jeito === 'nova' ? 0 : (jeito[0] === 'x' ? era.x : era.x + era.w) - x0, dy = jeito === 'nova' ? 0 : (jeito[1] === 'y' ? era.y : era.y + era.h) - y0
      setA(caber(entre(prender(fx, 0, 1), prender(fy, 0, 1), prender(x + dx, 0, 1), prender(y + dy, 0, 1))))
    }
    const fim = (v: PointerEvent) => {
      el.removeEventListener('pointermove', mover); el.removeEventListener('pointerup', fim); el.removeEventListener('pointercancel', fim)
      if (v.type === 'pointercancel') setA(era)
      // um toque fora: a caixa vai para lá
      else if (!comecou && jeito === 'nova') setA(caber({ ...era, x: x0 - era.w / 2, y: y0 - era.h / 2 }))
    }
    el.addEventListener('pointermove', mover); el.addEventListener('pointerup', fim); el.addEventListener('pointercancel', fim)
  }
  const confirmar = () => pronto({ x: r3(a.x), y: r3(a.y), w: r3(a.w), h: r3(a.h) })
  const teclas = (e: React.KeyboardEvent, tamanho: boolean) => {
    e.stopPropagation()
    const p = e.shiftKey ? 0.05 : 0.01, s = TECLAS[e.key]
    if (e.key === 'Enter') confirmar()
    else if (s) setA((x) => caber(tamanho ? { ...x, w: Math.min(x.w + s[0] * p, 1 - x.x), h: Math.min(x.h + s[1] * p, 1 - x.y) } : { ...x, x: x.x + s[0] * p, y: x.y + s[1] * p }))
    else if (['+', '=', '-'].includes(e.key)) { const f = e.key === '-' ? 1 / 1.1 : 1.1; setA((x) => caber({ x: x.x - (x.w * (f - 1)) / 2, y: x.y - (x.h * (f - 1)) / 2, w: x.w * f, h: x.h * f })) }
    else return
    e.preventDefault()
  }
  return (
    <>
      <div ref={fundo} className="dc-marcar" data-marcar onClick={(e) => e.stopPropagation()} onPointerDown={(e) => puxar(e, 'nova')}>
        <div ref={caixa} className="dc-marca" role="group" tabIndex={0} style={{ left: `${a.x * 100}%`, top: `${a.y * 100}%`, width: `${a.w * 100}%`, height: `${a.h * 100}%` }}
          aria-label="Parte que vai ficar borrada. As setas mudam de lugar, mais e menos mudam o tamanho, Enter borra, Esc desiste"
          onPointerDown={(e) => puxar(e, 'mover')} onKeyDown={(e) => teclas(e, false)}>
          {CANTOS.map((c, k) => (
            <i key={k} className="dc-canto" data-canto={k} style={{ left: c[0] === 'x' ? 0 : '100%', top: c[1] === 'y' ? 0 : '100%', cursor: k === 0 || k === 3 ? 'nwse-resize' : 'nesw-resize' }}
              {...(k === 3 ? { role: 'group', tabIndex: 0, 'aria-label': 'Tamanho da caixa. Use as setas', onKeyDown: (e: React.KeyboardEvent) => teclas(e, true) } : { 'aria-hidden': true })} onPointerDown={(e) => puxar(e, c)} />
          ))}
        </div>
      </div>
      {barra && createPortal(
        <div data-barra-marcar className={cx('flex items-center gap-2 border-t border-linha bg-painel px-3 pb-[max(4px,env(safe-area-inset-bottom))] pt-1', celular ? 'min-h-[52px] flex-wrap' : 'min-h-11')}>
          <p role="status" className="min-w-[180px] flex-1 text-[13px] leading-[18px] text-texto">{rotulo}</p>
          <span className={cx('flex gap-2', celular && 'max-[559px]:w-full')}>
            <Botao tam="sm" icone={X} className={cx(celular && '!h-11 flex-1')} onClick={cancelar}>Desistir</Botao>
            <Botao tam="sm" variante="primario" icone={Check} className={cx(celular && '!h-11 flex-1')} onClick={confirmar}>Borrar aqui</Botao>
          </span>
        </div>, barra)}
    </>
  )
}
