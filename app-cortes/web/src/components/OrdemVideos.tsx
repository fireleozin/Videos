import { useRef, useState } from 'react'
import type { DragEvent } from 'react'
import { ChevronDown, ChevronUp, Clock, GripVertical, Loader2 } from 'lucide-react'
import type { VideoPasta } from '../api/types'
import { Miniatura } from './Midia'
import { Botao, BotaoIcone } from './ui'
import { bytes, cx, mmss } from '../lib/formato'

export interface VideoOrdem extends VideoPasta {
  /** chave da fonte (pasta/arquivo) de onde o vídeo veio */
  origem: string
  marcado: boolean
}

/** Duração total legível: 754 → "12 min", 4000 → "1 h 07 min". */
function total(s: number) {
  const m = Math.round(s / 60)
  if (m < 1) return `${Math.round(s)} s`
  return m >= 60 ? `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, '0')} min` : `${m} min`
}

/** "Vídeos e ordem": marcar quais entram e arrastar (ou usar ↑/↓) para mudar a ordem. */
export function OrdemVideos({ videos, mudar, carregando }:
  { videos: VideoOrdem[]; mudar: (f: (v: VideoOrdem[]) => VideoOrdem[]) => void; carregando?: boolean }) {
  const [arrastado, setArrastado] = useState<string | null>(null)
  const [alvo, setAlvo] = useState<{ caminho: string; depois: boolean } | null>(null)
  const [anuncio, setAnuncio] = useState('')
  const lista = useRef<HTMLUListElement>(null)

  const marcados = videos.filter((v) => v.marcado)
  const duracaoMarcados = marcados.reduce((t, v) => t + (v.duracao ?? 0), 0)
  const semDuracao = marcados.some((v) => v.duracao == null)
  const posicao = new Map(marcados.map((v, i) => [v.caminho, i + 1]))

  function mover(caminho: string, destino: number) {
    mudar((l) => {
      const de = l.findIndex((v) => v.caminho === caminho)
      if (de < 0) return l
      const novo = [...l]
      const [item] = novo.splice(de, 1)
      const para = Math.max(0, Math.min(novo.length, destino > de ? destino - 1 : destino))
      novo.splice(para, 0, item)
      return novo
    })
  }

  function passo(v: VideoOrdem, dir: -1 | 1) {
    const i = videos.findIndex((x) => x.caminho === v.caminho)
    const j = i + dir
    if (j < 0 || j >= videos.length) return
    mover(v.caminho, dir === 1 ? j + 1 : j)
    setAnuncio(`${v.nome}: posição ${j + 1} de ${videos.length}`)
    // o React move a linha no DOM; devolve o foco ao mesmo botão (ou ao outro, se este ficou desativado)
    setTimeout(() => {
      const sel = (d: string) => lista.current?.querySelector<HTMLButtonElement>(`[data-ordem="${CSS.escape(v.caminho)}"][data-dir="${d}"]`)
      const b = sel(dir === -1 ? 'cima' : 'baixo')
      ;(b && !b.disabled ? b : sel(dir === -1 ? 'baixo' : 'cima'))?.focus()
    }, 0)
  }

  function sobre(e: DragEvent<HTMLLIElement>, v: VideoOrdem) {
    if (!arrastado) return
    e.preventDefault()
    e.dataTransfer.dropEffect = 'move'
    const r = e.currentTarget.getBoundingClientRect()
    const depois = e.clientY > r.top + r.height / 2
    if (alvo?.caminho !== v.caminho || alvo.depois !== depois) setAlvo({ caminho: v.caminho, depois })
  }

  function soltar(e: DragEvent<HTMLLIElement>) {
    if (!arrastado || !alvo) return
    e.preventDefault()
    e.stopPropagation()
    const i = videos.findIndex((x) => x.caminho === alvo.caminho)
    if (i >= 0) mover(arrastado, alvo.depois ? i + 1 : i)
    setArrastado(null)
    setAlvo(null)
  }

  /** 1.7.7: celular e GoPro misturados saem fora de ordem pelo nome; pela hora, saem como o dia aconteceu. Sem hora: no fim, como estavam. */
  const comHora = videos.filter((v) => v.gravado_em).length
  const semHora = videos.length - comHora
  function porHora() {
    mudar((l) => l.map((v, i) => ({ v, i })).sort((a, b) => (a.v.gravado_em ?? '9').localeCompare(b.v.gravado_em ?? '9') || a.i - b.i).map((x) => x.v))
    setAnuncio(`Vídeos na ordem em que foram gravados${semHora ? `; ${semHora} sem hora no fim` : ''}`)
  }

  const marcarTodos = (m: boolean) => mudar((l) => l.map((v) => ({ ...v, marcado: m })))

  return (
    <div className="mt-4">
      <div className="mb-2 flex flex-wrap items-center gap-x-3 gap-y-1">
        <h4 className="text-[13px] font-semibold text-texto">Vídeos e ordem</h4>
        <span className="num text-[13px] text-texto2">
          {marcados.length} de {videos.length} {videos.length === 1 ? 'vídeo marcado' : 'vídeos marcados'}
          {marcados.length > 0 && duracaoMarcados > 0 && <> · {semDuracao ? '+ de ' : ''}{total(duracaoMarcados)}</>}
        </span>
        {carregando && <Loader2 className="h-3.5 w-3.5 animate-spin text-primario-claro" aria-label="Lendo a pasta" />}
        <span className="ml-auto flex gap-1">
          {comHora > 1 && <Botao tam="sm" variante="fantasma" icone={Clock} onClick={porHora} title={semHora ? `${semHora} sem hora no arquivo vão para o fim` : undefined}>Ordenar pela hora da gravação</Botao>}
          <Botao tam="sm" variante="fantasma" disabled={marcados.length === videos.length} onClick={() => marcarTodos(true)}>Marcar todos</Botao>
          <Botao tam="sm" variante="fantasma" disabled={!marcados.length} onClick={() => marcarTodos(false)}>Desmarcar todos</Botao>
        </span>
      </div>
      <p className="mb-2 text-[12px] leading-[18px] text-texto3">Os vídeos entram nesta ordem. Arraste pela alça ou use as setas.</p>
      <ul ref={lista} className="max-h-[440px] divide-y divide-linha overflow-y-auto rounded-xl border border-linha" aria-label="Vídeos e ordem">
        {videos.map((v, i) => {
          const pos = posicao.get(v.caminho)
          const linhaAlvo = alvo?.caminho === v.caminho && arrastado && arrastado !== v.caminho
          return (
            <li key={v.caminho}
              onDragOver={(e) => sobre(e, v)} onDrop={soltar}
              className={cx('flex items-center gap-3 bg-painel2/40 py-2 pl-1.5 pr-2 transition-opacity',
                !v.marcado && 'bg-transparent', arrastado === v.caminho && 'opacity-40',
                linhaAlvo && (alvo!.depois ? 'shadow-[inset_0_-2px_0_rgb(var(--primario-contorno))]' : 'shadow-[inset_0_2px_0_rgb(var(--primario-contorno))]'))}>
              <span draggable aria-hidden title="Arraste para mudar a ordem"
                onDragStart={(e) => {
                  e.dataTransfer.effectAllowed = 'move'
                  e.dataTransfer.setData('text/plain', v.nome)
                  const li = e.currentTarget.closest('li')
                  if (li) e.dataTransfer.setDragImage(li, 24, li.offsetHeight / 2)
                  setArrastado(v.caminho)
                }}
                onDragEnd={() => { setArrastado(null); setAlvo(null) }}
                className="flex h-8 w-5 shrink-0 cursor-grab items-center justify-center rounded text-texto3 hover:bg-painel3 hover:text-texto active:cursor-grabbing">
                <GripVertical className="h-4 w-4" />
              </span>
              <span className={cx('num w-6 shrink-0 text-right text-[12px]', pos ? 'text-texto2' : 'text-texto3')}>{pos ?? '–'}</span>
              <label className="flex min-w-0 flex-1 cursor-pointer items-center gap-3">
                <input type="checkbox" className="h-4 w-4 shrink-0 cursor-pointer accent-primario" checked={v.marcado}
                  onChange={(e) => { const m = e.target.checked; mudar((l) => l.map((x) => (x.caminho === v.caminho ? { ...x, marcado: m } : x))) }} />
                <span className="relative h-9 w-16 shrink-0 overflow-hidden rounded-md bg-painel2">
                  <Miniatura src={v.miniatura_url} className={cx('h-full w-full', !v.marcado && 'opacity-[var(--apagado-icone-a)]')} vertical />
                </span>
                <span className="min-w-0 flex-1">
                  <span className={cx('block truncate text-[14px]', v.marcado ? 'text-texto' : 'text-texto3')} title={v.caminho}>{v.nome}</span>
                  <span className="num block text-[12px] text-texto3">{mmss(v.duracao)} · {bytes(v.tamanho)}{v.gravado_em && ` · gravado ${v.gravado_em.slice(8, 10)}/${v.gravado_em.slice(5, 7)} às ${v.gravado_em.slice(11, 16)}`}</span>
                </span>
              </label>
              <span className="flex shrink-0">
                <BotaoIcone icone={ChevronUp} rotulo={`Subir ${v.nome}`} data-ordem={v.caminho} data-dir="cima" disabled={i === 0}
                  onClick={() => passo(v, -1)} className="h-7 w-7" />
                <BotaoIcone icone={ChevronDown} rotulo={`Descer ${v.nome}`} data-ordem={v.caminho} data-dir="baixo" disabled={i === videos.length - 1}
                  onClick={() => passo(v, 1)} className="h-7 w-7" />
              </span>
            </li>
          )
        })}
      </ul>
      <p className="sr-only" aria-live="polite">{anuncio}</p>
    </div>
  )
}
