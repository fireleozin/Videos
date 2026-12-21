// O que todo painel de Ajustar tem: nome, Ver, ligar, copiar, apagar e o tempo.
import type { ReactNode } from 'react'
import { Copy, Play, Trash2, X } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { Aviso, Botao, BotaoIcone, Interruptor } from '../../../components/ui'
import { finalMaisPerto, janelaFinal, paraOrigem } from '../../../lib/destaq/edl.ts'
import type { Lugar } from '../../../lib/destaq/edl.ts'
import { useEditor } from '../editor'
import { mmssd } from '../nomes'
import { CampoTempo, semFoco } from './comum'

export function Moldura({ icone: Icone, cor = 'text-texto2', nome, onde, ligado, ligar, copiar, apagar, nomeApagar = 'Apagar', fora, children }:
  { icone: LucideIcon; cor?: string; nome: string; onde: Lugar; ligado?: boolean; ligar?: (v: boolean) => void; copiar?: () => void; apagar?: () => void; nomeApagar?: string
    /** só o que aparece no vídeo pode estar "de fora" */
    fora?: boolean; children: ReactNode }) {
  const { edl, irPara, escolher, relogio } = useEditor()
  const j = janelaFinal(edl, onde)
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="dc-toque shrink-0 border-b border-linha px-3 pb-2.5 pt-2">
        <div className="flex items-center gap-2">
          <Icone className={`h-4 w-4 shrink-0 ${cor}`} aria-hidden />
          <h3 className="min-w-0 flex-1 truncate text-[14px] font-semibold tracking-normal text-texto" title={nome}>{nome}</h3>
          {j && <span className="num shrink-0 text-[12px] text-texto2">{mmssd(j[0])} a {mmssd(j[1])}</span>}
          <BotaoIcone icone={X} rotulo="Soltar (Esc)" className="dc-quadrado -mr-1 border border-linha/70" {...semFoco} onClick={() => escolher(null)} />
        </div>
        <div className="mt-2 flex items-center gap-1.5">
          <Botao tam="sm" icone={Play} title="Toca a partir de 1 segundo antes" {...semFoco} onClick={() => (onde.inteiro || onde.video === undefined ? (relogio.ir(0), relogio.tocar()) : irPara(onde.video, onde.inicio ?? 0, { antes: 1, tocar: true }))}>Ver</Botao>
          {copiar && <BotaoIcone icone={Copy} rotulo="Copiar" className="dc-quadrado border border-linha/70" {...semFoco} onClick={copiar} />}
          {apagar && <BotaoIcone icone={Trash2} rotulo={nomeApagar} className="dc-quadrado border border-linha/70 hover:!text-erro" {...semFoco} onClick={apagar} />}
          <span className="flex-1" />
          {ligar && <Interruptor ligado={!!ligado} mudar={ligar} estados={{ ligado: 'Ligado', desligado: 'Desligado' }} />}
        </div>
      </div>
      <div className="dc-toque min-h-0 flex-1 overflow-y-auto">
        {fora && !j && <Aviso tipo="alerta" className="mx-3 mt-3">Este ponto foi cortado: isto não aparece no vídeo. Mude o começo ou devolva o pedaço na aba Fala.</Aviso>}
        {children}
      </div>
    </div>
  )
}

/** Começa e dura, com − e +. O começo é o do vídeo final (o da agulha); a duração é a da gravação. */
export function Tempos({ x, minimo = 0.1, mover, rotuloDura = 'Dura', semDura }: { x: { video: string; inicio: number; fim: number }; minimo?: number; mover: (n: { video: string; inicio: number; fim: number }) => void; rotuloDura?: string; semDura?: boolean }) {
  const { edl, projeto, relogio } = useEditor()
  const dur = x.fim - x.inicio, max = projeto.videos.find((v) => v.id === x.video)?.dur ?? Infinity
  const comeca = (inicio: number, video = x.video) => {
    const fimDoVideo = projeto.videos.find((v) => v.id === video)?.dur ?? max
    const a = Math.min(Math.max(0, inicio), fimDoVideo - minimo)
    mover({ video, inicio: r3(a), fim: r3(Math.min(a + dur, fimDoVideo)) })
    if (!relogio.tocando) relogio.ir(finalMaisPerto(edl, video, a))
  }
  const dura = (d: number) => mover({ video: x.video, inicio: x.inicio, fim: r3(Math.min(max, x.inicio + Math.max(minimo, d))) })
  return (
    <div className="space-y-2">
      <CampoTempo relogio rotulo="Começa" valor={finalMaisPerto(edl, x.video, x.inicio)} dar={(d) => comeca(x.inicio + d)} mudar={(t) => { const o = paraOrigem(edl, Math.min(t, edl.total_final)); if (o) comeca(o.s, o.video) }} />
      {!semDura && <CampoTempo rotulo={rotuloDura} valor={dur} min={minimo} dar={(d) => dura(dur + d)} mudar={dura} />}
    </div>
  )
}
export const r3 = (v: number) => Math.round(v * 1000) / 1000
