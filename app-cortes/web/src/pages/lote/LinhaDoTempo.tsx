import { useEffect, useMemo, useRef, useState } from 'react'
import { Minus, Plus } from 'lucide-react'
import type { LinhaDoTempo as Dados } from '../../api/types'
import { cx, mmss } from '../../lib/formato'
import { BotaoIcone, Esqueleto } from '../../components/ui'
import { cor } from '../../lib/tema'

export interface Faixa {
  chave: string
  rotulo: string
  inicio: number
  fim: number
  selecionada?: boolean
  apagada?: boolean
  cor?: string
}

const ALTURA_BARRAS = 64

/** Linha do tempo do vídeo original: intensidade do áudio, reações, fala e as faixas de cada corte. */
export function LinhaDoTempo({ dados, faixas, atual, aoBuscar, aoEscolher, carregando, legenda = true, dica = 'Clique para pular para qualquer ponto · clique no horário para ir ao corte' }: {
  dados?: Dados
  faixas: Faixa[]
  atual: number
  aoBuscar: (t: number) => void
  aoEscolher?: (chave: string) => void
  carregando?: boolean
  legenda?: boolean
  dica?: string
}) {
  const caixa = useRef<HTMLDivElement>(null)
  const [largura, setLargura] = useState(600)
  const [zoom, setZoom] = useState(1)
  useEffect(() => {
    const el = caixa.current
    if (!el) return
    const ro = new ResizeObserver(() => setLargura(el.clientWidth))
    ro.observe(el)
    setLargura(el.clientWidth)
    return () => ro.disconnect()
    // a caixa só existe depois que os dados chegam (antes aparece o esqueleto)
  }, [carregando, !dados])

  const W = Math.max(200, largura * zoom)
  const dur = dados?.duracao || 1
  const x = (t: number) => (t / dur) * W

  // passo das marcas de tempo conforme o zoom
  const marcas = useMemo(() => {
    const alvo = dur / ((W / 90) || 1)
    const passos = [10, 15, 30, 60, 120, 300, 600, 900, 1800]
    const p = passos.find((s) => s >= alvo) ?? 1800
    const l: number[] = []
    for (let t = 0; t <= dur; t += p) l.push(t)
    return l
  }, [dur, W])

  // centraliza a faixa selecionada quando há zoom
  useEffect(() => {
    const sel = faixas.find((f) => f.selecionada)
    if (sel && caixa.current && zoom > 1) caixa.current.scrollTo({ left: x(sel.inicio) - largura / 3, behavior: 'smooth' })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [faixas.find((f) => f.selecionada)?.chave, zoom])

  if (carregando || !dados) return <Esqueleto className="h-[132px] w-full rounded-xl" />

  const nb = dados.barras.length
  const bw = W / nb
  const dentro = (t: number) => faixas.find((f) => !f.apagada && t >= f.inicio && t <= f.fim)

  function clicar(e: React.MouseEvent<SVGSVGElement>) {
    const r = (e.currentTarget as SVGSVGElement).getBoundingClientRect()
    aoBuscar(((e.clientX - r.left) / W) * dur)
  }

  return (
    <div>
      <div className="mb-2 flex items-center justify-between">
        <div className="flex items-center gap-4 whitespace-nowrap text-[12px] text-texto3">
          {legenda && (
            <>
              <span className="flex items-center gap-1.5"><span className="h-2.5 w-1 rounded-sm bg-texto3" />Volume da fala</span>
              <span className="flex items-center gap-1.5"><span className="h-1 w-3 rounded-full bg-tl-risada" />Risadas e reações</span>
              <span className="flex items-center gap-1.5"><span className="h-2.5 w-3 rounded-sm bg-tl-corte shadow-fio" />Cortes</span>
            </>
          )}
        </div>
        <div className="flex items-center gap-1">
          <BotaoIcone icone={Minus} rotulo="Diminuir zoom" disabled={zoom <= 1} onClick={() => setZoom((z) => Math.max(1, z / 2))} className="h-7 w-7" />
          <span className="num w-8 text-center text-[12px] text-texto2">{zoom}×</span>
          <BotaoIcone icone={Plus} rotulo="Aumentar zoom" disabled={zoom >= 16} onClick={() => setZoom((z) => Math.min(16, z * 2))} className="h-7 w-7" />
        </div>
      </div>
      <div ref={caixa} className="overflow-x-auto rounded-xl border border-linha bg-tl-fundo">
        <svg width={W} height={132} className="block cursor-crosshair select-none" onClick={clicar} role="img" aria-label="Linha do tempo do vídeo">
          {/* faixas dos cortes (fundo) */}
          {faixas.map((f) => (
            <rect key={`bg-${f.chave}-${f.inicio}`} x={x(f.inicio)} y={20} width={Math.max(2, x(f.fim) - x(f.inicio))} height={ALTURA_BARRAS + 8}
              fill={f.cor ?? cor('tl-corte')} opacity={f.apagada ? 0.06 : f.cor ? 0.35 : f.selecionada ? 0.28 : 0.16} />
          ))}
          {/* barras de intensidade */}
          {dados.barras.map((v, i) => {
            const t = (i / nb) * dur
            const f = dentro(t)
            const h = Math.max(2, v * ALTURA_BARRAS)
            return <rect key={i} x={i * bw + bw * 0.15} y={24 + ALTURA_BARRAS - h} width={Math.max(1, bw * 0.7)} height={h} rx={Math.min(1.5, bw / 3)}
              fill={f ? (f.cor ?? (f.selecionada ? cor('tl-fala-escolhido') : cor('tl-fala-corte'))) : cor('tl-fala')} />
          })}
          {/* reações */}
          {dados.reacoes.map(([a, b], i) => (
            <rect key={`r${i}`} x={x(a)} y={98} width={Math.max(3, x(b) - x(a))} height={4} rx={2} fill={cor('tl-risada')} />
          ))}
          {/* fala */}
          {dados.fala.map(([a, b], i) => (
            <rect key={`f${i}`} x={x(a)} y={106} width={Math.max(1, x(b) - x(a))} height={2} fill={cor('tl-grade')} />
          ))}
          {/* marcas de tempo */}
          {marcas.map((t) => (
            <g key={t}>
              <line x1={x(t)} x2={x(t)} y1={112} y2={116} stroke={cor('tl-grade')} />
              {x(t) < W - 36 && <text x={x(t) + 3} y={127} fill={cor('texto3')} fontSize={11} className="num">{mmss(t)}</text>}
            </g>
          ))}
          {/* rótulos dos cortes (horário; clicáveis) */}
          {faixas.filter((f, i) => (!f.apagada || f.selecionada) && faixas.findIndex((g) => g.chave === f.chave) === i).map((f) => (
            <g key={`lb-${f.chave}-${f.inicio}`} className="cursor-pointer" onClick={(e) => { e.stopPropagation(); aoEscolher?.(f.chave); aoBuscar(f.inicio) }}>
              <rect x={x(f.inicio)} y={3} width={Math.max(10 + f.rotulo.length * 6.4, x(f.fim) - x(f.inicio))} height={15} rx={4}
                fill={f.cor ?? cor('tl-corte')} style={{ opacity: f.cor || f.selecionada ? 1 : 'var(--tl-apagado-a)' }} />
              <text x={x(f.inicio) + 5} y={14} fill={f.cor ? cor('capitulo-texto') : cor('tl-corte-texto')} fontSize={10} fontWeight={700}>{f.rotulo}</text>
              <rect x={x(f.inicio)} y={20} width={Math.max(4, x(f.fim) - x(f.inicio))} height={ALTURA_BARRAS + 8} fill="transparent" />
            </g>
          ))}
          {/* cabeça de leitura */}
          <line x1={x(atual)} x2={x(atual)} y1={0} y2={116} stroke={cor('texto')} strokeWidth={1.5} />
          <circle cx={x(atual)} cy={2} r={3} fill={cor('texto')} />
        </svg>
      </div>
      <div className={cx('mt-1.5 flex justify-between gap-3 text-[12px] text-texto3')}>
        <span className="min-w-0">{dica}</span>
        <span className="num shrink-0 whitespace-nowrap">{mmss(atual)} / {mmss(dur)}</span>
      </div>
    </div>
  )
}
