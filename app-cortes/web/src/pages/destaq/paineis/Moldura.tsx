// O que todo painel de Ajustar tem: nome, Ver, ligar, copiar, apagar e o tempo.
import type { ReactNode } from 'react'
import { Copy, Play, Trash2, X } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { Aviso, Botao, BotaoIcone, Interruptor } from '../../../components/ui'
import { finalMaisPerto, finalParaMontado, janelaFinal, montadoParaFinal, paraOrigem } from '../../../lib/destaq/edl.ts'
import type { Lugar } from '../../../lib/destaq/edl.ts'
import { useEditor } from '../editor'
import { duracao, mmssd } from '../nomes'
import { CampoTempo, semFoco } from './comum'
import { musicaDe } from '../linha/tempo'

export function Moldura({ icone: Icone, cor = 'text-texto2', nome, onde, ligado, ligar, copiar, apagar, nomeApagar = 'Apagar', fora, children }:
  { icone: LucideIcon; cor?: string; nome: string; onde: Lugar; ligado?: boolean; ligar?: (v: boolean) => void; copiar?: () => void; apagar?: () => void; nomeApagar?: string
    /** só o que aparece no vídeo pode estar "de fora" */
    fora?: boolean; children: ReactNode }) {
  const { edl, irPara, escolher, relogio } = useEditor()
  const j = janelaFinal(edl, onde), narracao = (onde.linha ?? null) !== null
  const ver = () => {
    if (narracao) { relogio.ir(Math.max(0, (j?.[0] ?? 0) - 1)); relogio.tocar() } else if (onde.inteiro || onde.video === undefined) { relogio.ir(0); relogio.tocar() } else irPara(onde.video, onde.inicio ?? 0, { antes: 1, tocar: true })
  }
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="dc-toque shrink-0 border-b border-linha px-3 pb-2.5 pt-2">
        <div className="flex items-center gap-2">
          <Icone className={`h-4 w-4 shrink-0 ${cor}`} aria-hidden />
          <div className="min-w-0 flex-1">
            <h3 className="truncate text-[14px] font-semibold leading-5 tracking-normal text-texto" title={nome}>{nome}</h3>
            {j && <p className="num text-[12px] leading-4 text-texto2">{mmssd(j[0])} a {mmssd(j[1])}</p>}
          </div>
          <BotaoIcone icone={X} rotulo="Soltar (Esc)" className="dc-quadrado -mr-1 border border-linha/70" {...semFoco} onClick={() => escolher(null)} />
        </div>
        <div className="mt-2 flex items-center gap-1.5">
          <Botao tam="sm" icone={Play} title="Toca a partir de 1 segundo antes" {...semFoco} onClick={ver}>Ver</Botao>
          {copiar && <BotaoIcone icone={Copy} rotulo="Copiar" className="dc-quadrado border border-linha/70" {...semFoco} onClick={copiar} />}
          {apagar && <BotaoIcone icone={Trash2} rotulo={nomeApagar} className="dc-quadrado border border-linha/70 hover:!text-erro" {...semFoco} onClick={apagar} />}
          <span className="flex-1" />
          {ligar && <Interruptor ligado={!!ligado} mudar={ligar} estados={{ ligado: 'Ligado', desligado: 'Desligado' }} />}
        </div>
      </div>
      <div className="dc-toque min-h-0 flex-1 overflow-y-auto">
        {fora && !j && <Aviso tipo="alerta" className="mx-3 mt-3">{narracao ? 'O vídeo ficou mais curto e acaba antes deste ponto: ela não toca. Mude o começo.' : 'Este ponto foi cortado: isto não aparece no vídeo. Mude o começo ou devolva o pedaço na aba Fala.'}</Aviso>}
        {children}
      </div>
    </div>
  )
}

/** Começa e dura da música, no tempo do vídeo pronto: ela passa de um vídeo para o outro sem parar. */
export function TemposMusica({ onde, mudar }: { onde: Lugar; mudar: (n: { video: string; inicio: number; video_fim: string; fim: number }) => void }) {
  const { edl, relogio } = useEditor()
  const j = janelaFinal(edl, onde), total = edl.total_final
  if (!j) return <p className="text-[13px] leading-5 text-texto2">O pedaço onde ela tocava foi cortado. Ligue “No vídeo todo” ou apague.</p>
  const [a, b] = j, d = b - a
  const por = (x: number, y: number) => { const m = musicaDe(edl, x, y); if (m) mudar(m) }
  const comeca = (t: number) => { const x = Math.min(Math.max(0, t), total - 1); por(x, Math.min(total, x + d)); if (!relogio.tocando) relogio.ir(x) }
  const dura = (v: number) => por(a, Math.min(total, a + Math.max(1, v)))
  return (
    <div className="space-y-2">
      <CampoTempo relogio rotulo="Começa" valor={a} dar={(x) => comeca(a + x)} mudar={comeca} />
      <CampoTempo rotulo="Dura" valor={d} min={1} dar={(x) => dura(d + x)} mudar={dura} />
      {b > total - 0.1 && <p className="text-[12px] leading-[18px] text-texto3">Vai até o fim do vídeo pronto.</p>}
    </div>
  )
}

/** Começo da narração: um ponto do vídeo pronto, que não muda quando uma cena muda de lugar. */
export function TempoNarracao({ item, mover }: { item: { linha?: number | null; dur?: number; inicio: number; fim: number }; mover: (linha: number) => void }) {
  const { edl, relogio } = useEditor()
  const linha = item.linha ?? 0, dur = item.dur ?? item.fim - item.inicio, comeca = montadoParaFinal(edl, linha), falta = comeca + dur - edl.total_final
  const por = (t: number) => { const x = Math.min(Math.max(0, t), Math.max(0, edl.total_final - 0.5)); mover(r3(finalParaMontado(edl, x))); if (!relogio.tocando) relogio.ir(x) }
  return (
    <div className="space-y-2">
      <CampoTempo relogio rotulo="Começa" valor={comeca} dar={(d) => por(comeca + d)} mudar={por} />
      <p className="text-[12px] leading-[18px] text-texto3">{falta > 0.1 ? `O vídeo acaba antes: ${falta >= dur ? 'ela não toca' : `os últimos ${duracao(falta)} dela não entram`}.` : `Dura ${duracao(dur)}. Fica neste tempo mesmo que as cenas mudem de lugar.`}</p>
    </div>
  )
}

/** Começa e dura, com − e +, no tempo do vídeo pronto. `daGravacao`: a duração é a do trecho gravado (câmera lenta, replay). */
export function Tempos({ x, minimo = 0.1, mover, rotuloDura = 'Dura', semDura, daGravacao }: { x: { video: string; inicio: number; fim: number }; minimo?: number; mover: (n: { video: string; inicio: number; fim: number }) => void; rotuloDura?: string; semDura?: boolean; daGravacao?: boolean }) {
  const { edl, projeto, relogio } = useEditor()
  const dur = x.fim - x.inicio, max = projeto.videos.find((v) => v.id === x.video)?.dur ?? Infinity
  const comeca = (inicio: number, video = x.video) => {
    const fimDoVideo = projeto.videos.find((v) => v.id === video)?.dur ?? max
    const a = Math.min(Math.max(0, inicio), fimDoVideo - minimo)
    mover({ video, inicio: r3(a), fim: r3(Math.min(a + dur, fimDoVideo)) })
    if (!relogio.tocando) relogio.ir(finalMaisPerto(edl, video, a))
  }
  // passou de um corte ou de uma câmera lenta: o que conta é o que se vê, igual ao de cima do painel
  const j = daGravacao ? null : janelaFinal(edl, x), mostrada = j ? j[1] - j[0] : dur
  const dura = (d: number) => {
    const o = j && paraOrigem(edl, Math.min(edl.total_final, j[0] + Math.max(minimo, d)) - 5e-4)
    daOrigem(o ? (o.video === x.video && o.s > x.inicio ? o.s + 5e-4 - x.inicio : max) : d)
  }
  const daOrigem = (d: number) => mover({ video: x.video, inicio: x.inicio, fim: r3(Math.min(max, x.inicio + Math.max(minimo, d))) })
  return (
    <div className="space-y-2">
      <CampoTempo relogio rotulo="Começa" valor={finalMaisPerto(edl, x.video, x.inicio)} dar={(d) => comeca(x.inicio + d)} mudar={(t) => { const o = paraOrigem(edl, Math.min(t, edl.total_final)); if (o) comeca(o.s, o.video) }} />
      {!semDura && <CampoTempo rotulo={rotuloDura} valor={mostrada} min={minimo} dar={(d) => dura(mostrada + d)} mudar={dura} />}
      {!semDura && x.fim > max - 0.02 && <p className="text-[12px] leading-[18px] text-texto3">Vai até o fim deste vídeo, que é o limite.</p>}
    </div>
  )
}
export const r3 = (v: number) => Math.round(v * 1000) / 1000
