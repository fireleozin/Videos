import { useEffect, useMemo, useRef, useState } from 'react'
import { Headphones, Plus, RotateCcw, Trash2 } from 'lucide-react'
import type { Corte, Trecho, VideoLote } from '../../../api/types'
import type { Onda } from '../../../api/tiposEditor'
import { apiEditor } from '../../../api/editorApi'
import { Botao, BotaoIcone, Esqueleto, Interruptor, Segmentado, Selecao } from '../../../components/ui'
import { cx, mmss } from '../../../lib/formato'
import { cor } from '../../../lib/tema'
import { CampoTempo } from '../CampoTempo'
import { blocos, mesmosTrechos, trechosOriginais } from './tempoCorte'

export const MARGEM = 15          // quanto dá para puxar para fora do trecho original, para cada lado
const ALTURA = 76
const GRUDA = 0.3                 // "grudar nas palavras": até 0,3 s da borda de uma palavra

/** Fala que entra no começo e no fim (a legenda acompanha os tempos). */
function falaNaBorda(onda: Onda | undefined, ini: number, fim: number) {
  const dentro = (onda?.palavras ?? []).filter((w) => w[0] >= ini - 0.05 && w[0] < fim)
  return { comeco: dentro.slice(0, 6).map((w) => w[2]).join(' '), fim: dentro.slice(-6).map((w) => w[2]).join(' '), n: dentro.length }
}

function Onda1({ loteId, t, k, original, duracaoVideo, mudar, gruda, aoOuvir, nVideo, videos, trocarVideo, apagar }: {
  loteId: string
  t: Trecho
  k: number
  original: Trecho | null
  duracaoVideo?: number
  mudar: (ini: number, fim: number) => void
  gruda: boolean
  aoOuvir: (k: number, ponta: 'comeco' | 'fim') => void
  nVideo: number
  videos: VideoLote[]
  trocarVideo: (id: string) => void
  /** ausente quando é o único trecho */
  apagar?: () => void
}) {
  const base = original ?? t
  const jIni = Math.max(0, Math.min(base.inicio, t.inicio) - MARGEM)
  const jFim = Math.min(duracaoVideo || Infinity, Math.max(base.fim, t.fim) + MARGEM)
  const [onda, setOnda] = useState<Onda>()
  const [erro, setErro] = useState(false)
  // a janela só é pedida de novo quando a ponta sai dela (arrastar não refaz o pedido)
  const janela = useRef<[number, number]>([jIni, jFim])
  if (t.inicio < janela.current[0] || t.fim > janela.current[1]) janela.current = [jIni, jFim]
  const [wIni, wFim] = janela.current
  useEffect(() => {
    let vivo = true
    setErro(false)
    apiEditor.onda(loteId, t.video, wIni, wFim, 360).then((d) => vivo && setOnda(d)).catch(() => vivo && setErro(true))
    return () => { vivo = false }
  }, [loteId, t.video, wIni, wFim])
  const caixa = useRef<HTMLDivElement>(null)
  const [arrasto, setArrasto] = useState<null | { ponta: 'ini' | 'fim'; valor: number }>(null)
  const ini = arrasto?.ponta === 'ini' ? arrasto.valor : t.inicio
  const fim = arrasto?.ponta === 'fim' ? arrasto.valor : t.fim
  const span = Math.max(wFim - wIni, 0.5)
  const pct = (s: number) => `${((s - wIni) / span) * 100}%`
  const lim = { ini: [Math.max(0, base.inicio - MARGEM), fim - 0.5], fim: [ini + 0.5, Math.min(duracaoVideo || Infinity, base.fim + MARGEM)] }

  function grudar(s: number, ponta: 'ini' | 'fim') {
    if (!gruda || !onda) return s
    // começo: logo antes de uma palavra; fim: logo depois
    let melhor = s
    let dist = GRUDA
    for (const [a, b] of onda.palavras) {
      const alvo = ponta === 'ini' ? a - 0.08 : b + 0.12
      if (Math.abs(alvo - s) < dist) { dist = Math.abs(alvo - s); melhor = alvo }
    }
    return melhor
  }
  function valorDe(clientX: number, ponta: 'ini' | 'fim') {
    const r = caixa.current!.getBoundingClientRect()
    const s = wIni + ((clientX - r.left) / r.width) * span
    const [a, b] = lim[ponta]
    return Math.round(Math.min(Math.max(grudar(s, ponta), a), b) * 20) / 20
  }
  function soltar() {
    if (!arrasto) return
    const v = arrasto.valor
    setArrasto(null)
    if (arrasto.ponta === 'ini' && Math.abs(v - t.inicio) > 0.02) mudar(v, t.fim)
    if (arrasto.ponta === 'fim' && Math.abs(v - t.fim) > 0.02) mudar(t.inicio, v)
  }
  function tecla(e: React.KeyboardEvent, ponta: 'ini' | 'fim') {
    const d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
    if (!d) return
    e.preventDefault()
    const passo = e.shiftKey ? 1 : 0.1
    const [a, b] = lim[ponta]
    const atual = ponta === 'ini' ? t.inicio : t.fim
    const novo = Math.round(Math.min(Math.max(atual + d * passo, a), b) * 100) / 100
    if (ponta === 'ini') mudar(novo, t.fim)
    else mudar(t.inicio, novo)
  }
  const borda = falaNaBorda(onda, ini, fim)
  const mudou = original && (Math.abs(original.inicio - t.inicio) > 0.05 || Math.abs(original.fim - t.fim) > 0.05)

  const alca = (ponta: 'ini' | 'fim') => {
    const s = ponta === 'ini' ? ini : fim
    return (
      <div role="slider" tabIndex={0} aria-label={ponta === 'ini' ? `Início do trecho ${k + 1}` : `Fim do trecho ${k + 1}`}
        aria-valuemin={Math.round(lim[ponta][0] * 10) / 10} aria-valuemax={Math.round(lim[ponta][1] * 10) / 10} aria-valuenow={Math.round(s * 10) / 10}
        aria-valuetext={mmss(s)} title="Arraste (ou use as setas; Shift = 1 s)"
        onKeyDown={(e) => tecla(e, ponta)}
        onPointerDown={(e) => { e.preventDefault(); (e.target as HTMLElement).setPointerCapture(e.pointerId); setArrasto({ ponta, valor: s }) }}
        onPointerMove={(e) => arrasto?.ponta === ponta && setArrasto({ ponta, valor: valorDe(e.clientX, ponta) })}
        onPointerUp={soltar} onPointerCancel={soltar}
        className="group absolute top-0 z-10 flex h-full w-5 -translate-x-1/2 cursor-ew-resize touch-none items-center justify-center outline-none"
        style={{ left: pct(s) }}>
        <span className="h-full w-[3px] rounded-full bg-primario-contorno group-focus-visible:ring-2 group-focus-visible:ring-foco" />
        <span className="absolute top-1/2 flex h-7 w-3.5 -translate-y-1/2 items-center justify-center rounded-[4px] border border-primario-contorno bg-primario shadow">
          <span className="h-3.5 w-[3px] rounded-full border-x border-primario-texto/60" />
        </span>
        <span className={cx('num pointer-events-none absolute -top-5 whitespace-nowrap rounded bg-painel3 px-1 text-[11px] text-texto',
          arrasto?.ponta === ponta ? 'opacity-100' : 'opacity-0 group-hover:opacity-100 group-focus-visible:opacity-100')}>{mmss(s)}</span>
      </div>
    )
  }

  return (
    <div className="rounded-xl border border-linha bg-painel2/40 p-3">
      <div className="mb-2 flex flex-wrap items-center gap-x-3 gap-y-1.5">
        <span className="text-[13px] font-medium text-texto">Trecho {k + 1}</span>
        {nVideo > 0 && (videos.length <= 5 ? (
          <span className="flex items-center gap-1.5" role="group" aria-label={`Vídeo do trecho ${k + 1}`}>
            <span className="text-[12px] text-texto3">Vídeo</span>
            <Segmentado tam="sm" valor={t.video} mudar={trocarVideo} opcoes={videos.map((v, j) => ({ valor: v.id, rotulo: String(j + 1) }))} />
          </span>
        ) : (
          <Selecao aria-label={`Vídeo do trecho ${k + 1}`} value={t.video} className="w-[112px]" onChange={(e) => trocarVideo(e.target.value)}>
            {videos.map((v, j) => <option key={v.id} value={v.id}>Vídeo {j + 1}</option>)}
          </Selecao>
        ))}
        <span className="flex items-center gap-1.5">
          <CampoTempo rotulo={`Início do trecho ${k + 1}`} valor={t.inicio} min={lim.ini[0]} max={t.fim - 0.5} mudar={(s) => mudar(s, t.fim)} />
          <span className="text-texto3">–</span>
          <CampoTempo rotulo={`Fim do trecho ${k + 1}`} valor={t.fim} min={t.inicio + 0.5} max={lim.fim[1] === Infinity ? undefined : lim.fim[1]} mudar={(s) => mudar(t.inicio, s)} />
        </span>
        <span className="num text-[12px] text-texto2">{mmss(fim - ini)}</span>
        <span className="ml-auto flex items-center gap-1">
          <Botao tam="sm" variante="fantasma" icone={Headphones} onClick={() => aoOuvir(k, 'comeco')} title="Toca os 3 primeiros segundos do trecho">Começo</Botao>
          <Botao tam="sm" variante="fantasma" icone={Headphones} onClick={() => aoOuvir(k, 'fim')} title="Toca os 3 últimos segundos do trecho">Fim</Botao>
          {mudou && <Botao tam="sm" variante="fantasma" icone={RotateCcw} onClick={() => mudar(original!.inicio, original!.fim)}
            title={`Volta para ${mmss(original!.inicio)}–${mmss(original!.fim)}`}>Original</Botao>}
          {apagar && <BotaoIcone icone={Trash2} rotulo={`Apagar o trecho ${k + 1}`} onClick={apagar} />}
        </span>
      </div>
      {erro ? (
        <p className="rounded-lg border border-linha px-3 py-4 text-center text-[13px] text-texto2">Não deu para ler o som deste vídeo. Use os campos de tempo acima.</p>
      ) : !onda ? <Esqueleto className="h-[76px] w-full rounded-lg" /> : (
        <div ref={caixa} className="relative select-none rounded-lg bg-tl-fundo" style={{ height: ALTURA }}
          onPointerMove={(e) => arrasto && setArrasto({ ponta: arrasto.ponta, valor: valorDe(e.clientX, arrasto.ponta) })}
          onPointerUp={soltar}>
          <svg className="absolute inset-0 h-full w-full" viewBox={`0 0 ${onda.barras.length} ${ALTURA}`} preserveAspectRatio="none" aria-hidden>
            {onda.barras.map((v, i) => {
              const s = wIni + (i / onda.barras.length) * span
              const dentro = s >= ini && s <= fim
              const h = Math.max(2, v * (ALTURA - 10))
              return <rect key={i} x={i + 0.15} y={(ALTURA - h) / 2} width={0.7} height={h} fill={dentro ? cor('tl-fala-escolhido') : cor('tl-fala')} />
            })}
          </svg>
          {/* o que fica de fora fica apagado; a moldura mostra o trecho original */}
          <div className="pointer-events-none absolute inset-y-0 left-0 bg-fundo/55" style={{ width: pct(ini) }} />
          <div className="pointer-events-none absolute inset-y-0 right-0 bg-fundo/55" style={{ left: pct(fim) }} />
          {original && <div className="pointer-events-none absolute inset-y-1 rounded border border-dashed border-texto3/70"
            style={{ left: pct(original.inicio), width: `calc(${pct(original.fim)} - ${pct(original.inicio)})` }} title="Trecho original" />}
          {alca('ini')}
          {alca('fim')}
        </div>
      )}
      {onda && (
        <div className="mt-2 grid grid-cols-2 gap-3 text-[12px] leading-[18px]">
          <p className="min-w-0 truncate text-texto2" title={borda.comeco}><span className="text-texto3">Começa em: </span>{borda.comeco ? `“${borda.comeco}…”` : <span className="text-texto3">sem fala</span>}</p>
          <p className="min-w-0 truncate text-right text-texto2" title={borda.fim}><span className="text-texto3">Termina em: </span>{borda.fim ? `“…${borda.fim}”` : <span className="text-texto3">sem fala</span>}</p>
        </div>
      )}
    </div>
  )
}

/** E1: arrastar o início e o fim de cada trecho (±15 s do original), com a onda do som e a fala das pontas. */
export function AjusteTrechos({ c, loteId, videos, mudar, aoOuvir }: {
  c: Corte
  loteId: string
  videos: VideoLote[]
  mudar: (fn: (c: Corte) => void) => void
  /** toca um pedaço do corte (tempo do corte) no player do editor */
  aoOuvir: (de: number, ate: number) => void
}) {
  const [gruda, setGruda] = useState(true)
  const orig = trechosOriginais(c)
  const bs = useMemo(() => blocos(c.trechos), [c.trechos])
  const diferente = orig && !mesmosTrechos(orig, c.trechos)

  function mudarTrecho(k: number, ini: number, fim: number) {
    mudar((x) => {
      // guarda como estava antes do primeiro ajuste (quando o motor não guardou)
      if (!x.sugestao_original?.trechos?.length && !x.trechos_originais) x.trechos_originais = x.trechos.map((t) => ({ ...t }))
      x.trechos[k] = { ...x.trechos[k], inicio: Math.round(ini * 100) / 100, fim: Math.round(fim * 100) / 100 }
    })
  }
  function ouvir(k: number, ponta: 'comeco' | 'fim') {
    const b = bs[k]
    if (!b) return
    if (ponta === 'comeco') aoOuvir(b.t0, b.t0 + Math.min(3, b.dur))
    else aoOuvir(b.t0 + Math.max(0, b.dur - 3), b.t0 + b.dur)
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-[13px] leading-5 text-texto2">Arraste as alças amarelas para começar antes ou terminar depois (até {MARGEM} s além do trecho original). A legenda acompanha sozinha.</p>
        {diferente && (
          <Botao tam="sm" icone={RotateCcw} onClick={() => mudar((x) => { x.trechos = orig!.map((t) => ({ ...t })) })}>Voltar ao original</Botao>
        )}
      </div>
      <Interruptor compacto ligado={gruda} mudar={setGruda} rotulo="Grudar nas palavras"
        descricao="A ponta para logo antes ou logo depois de uma palavra (não corta a fala no meio)." />
      {c.trechos.map((t, k) => (
        <Onda1 key={k} loteId={loteId} t={t} k={k} original={orig && orig[k] && orig[k].video === t.video ? orig[k] : null}
          duracaoVideo={videos.find((v) => v.id === t.video)?.duracao} gruda={gruda} aoOuvir={ouvir}
          nVideo={videos.length > 1 ? videos.findIndex((v) => v.id === t.video) + 1 : 0} videos={videos}
          trocarVideo={(id) => mudar((x) => { x.trechos[k].video = id })}
          apagar={c.trechos.length > 1 ? () => mudar((x) => { x.trechos.splice(k, 1) }) : undefined}
          mudar={(ini, fim) => mudarTrecho(k, ini, fim)} />
      ))}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Botao tam="sm" variante="fantasma" icone={Plus} className="-ml-2.5 text-primario-claro hover:text-primario-claro"
          onClick={() => mudar((x) => { const u = x.trechos[x.trechos.length - 1]; x.trechos.push({ video: u.video, inicio: u.fim + 1, fim: u.fim + 11 }) })}>
          Adicionar trecho
        </Botao>
        <p className="text-[12px] leading-[18px] text-texto3">Depois, “Atualizar prévia” mostra como ficou.</p>
      </div>
    </div>
  )
}
