// A barra embaixo do vídeo: tocar, tempo, volume, áreas do TikTok, foco e tela cheia.
import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { Eye, Focus, Info, Maximize, Minimize, MoreHorizontal, Pause, Play, ScanLine, Volume1, Volume2, VolumeX } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { Botao, BotaoIcone, Deslizante, Interruptor } from '../../../components/ui'
import { cx } from '../../../lib/formato'
import { Balao } from '../Balao'
import { useEditor } from '../editor'
import { SeloProtecoes } from '../EstadosEditor'
import { mmssd } from '../nomes'

export const semRoubarFoco = (e: React.MouseEvent) => e.preventDefault()
const VERDADE = 'Cortes e legenda são de verdade; zoom, tremor e câmera lenta são aproximados. Para conferir, use "Ver este momento".'

function BotaoBalao({ icone, rotulo, classe, largura, children }: { icone: LucideIcon; rotulo: string; classe: string; largura: number; children: ReactNode }) {
  const [aberto, setAberto] = useState(false)
  const ancora = useRef<HTMLSpanElement>(null)
  return (
    <span ref={ancora} className="inline-flex shrink-0">
      <BotaoIcone icone={icone} rotulo={rotulo} className={classe} ativo={aberto} aria-expanded={aberto} aria-haspopup="dialog" onMouseDown={semRoubarFoco} onClick={() => setAberto(!aberto)} />
      {aberto && <Balao ancora={ancora} fechar={() => setAberto(false)} rotulo={rotulo} largura={largura}>{children}</Balao>}
    </span>
  )
}

export function useTocando(): boolean {
  const { relogio } = useEditor()
  const [v, setV] = useState(relogio.tocando)
  useEffect(() => relogio.assinarEstado(setV), [relogio])
  return v
}

interface Props { volume: number; setVolume: (v: number) => void; zonas: boolean; setZonas: (v: boolean) => void; cheia: boolean; setCheia: (v: boolean) => void }
export function BarraPrevia({ volume, setVolume, zonas, setZonas, cheia, setCheia }: Props) {
  const { relogio, edl, largura, projeto, foco, setFoco, verMomento } = useEditor()
  const tocando = useTocando()
  const celular = largura === 'celular', vertical = projeto.formato === 'vertical', vazio = edl.total_final <= 0
  const quad = cx('border border-linha/70', celular && 'h-11 w-11')
  const tempo = useRef<HTMLSpanElement>(null)
  useEffect(() => {
    let antes = ''
    return relogio.assinar((t) => { const x = mmssd(t); if (x !== antes && tempo.current) { antes = x; tempo.current.textContent = x } })
  }, [relogio])
  const barraVolume = <Deslizante rotulo="Volume da prévia" valor={volume} min={0} max={100} passo={5} mudar={setVolume} />
  const Som = volume === 0 ? VolumeX : volume < 50 ? Volume1 : Volume2
  return (
    <div className={cx('flex shrink-0 items-center border-t border-linha bg-painel', celular ? 'h-[52px] gap-1.5 px-2' : 'h-10 gap-1 px-2')} data-barra-previa>
      <BotaoIcone icone={tocando ? Pause : Play} rotulo={tocando ? 'Pausar (Espaço)' : 'Tocar (Espaço)'} className={cx(quad, 'text-texto')} disabled={vazio} onMouseDown={semRoubarFoco} onClick={() => relogio.alternar()} />
      <span className="num mx-1 whitespace-nowrap text-[13px] text-texto2"><span ref={tempo} className="inline-block min-w-[44px] font-medium text-texto" />{!celular && <> / {mmssd(edl.total_final)}</>}</span>
      <span className="flex-1" />
      {largura !== 'pc' && <SeloProtecoes />}
      {celular && <Botao tam="sm" icone={Eye} className="h-11" disabled={vazio} onClick={verMomento} title="Mostra 10 segundos com tudo pronto, igual ao vídeo final" aria-label="Ver este momento"><span className="max-[379px]:hidden">Ver</span></Botao>}
      {celular ? (
        <BotaoBalao icone={MoreHorizontal} rotulo="Mais opções da prévia" classe={quad} largura={320}>
          <div className="space-y-4">
            {barraVolume}
            {vertical && <Interruptor rotulo="Mostrar os botões do TikTok" ligado={zonas} mudar={setZonas} />}
            <Botao tam="lg" icone={cheia ? Minimize : Maximize} className="w-full" onClick={() => setCheia(!cheia)}>{cheia ? 'Sair da tela cheia' : 'Ver em tela cheia'}</Botao>
            <p className="border-t border-linha pt-3 text-[13px] leading-5 text-texto2">{VERDADE}</p>
          </div>
        </BotaoBalao>
      ) : (
        <>
          <BotaoBalao icone={Info} rotulo="O que é de verdade nesta prévia" classe={quad} largura={300}><p className="text-[13px] leading-5 text-texto2">{VERDADE}</p></BotaoBalao>
          <BotaoBalao icone={Som} rotulo={volume === 0 ? 'Volume da prévia: sem som' : 'Volume da prévia'} classe={quad} largura={240}>{barraVolume}</BotaoBalao>
          {vertical && <BotaoIcone icone={ScanLine} rotulo={zonas ? 'Esconder os botões do TikTok' : 'Mostrar o que os botões do TikTok cobrem'} aria-pressed={zonas} ativo={zonas} className={quad} onMouseDown={semRoubarFoco} onClick={() => setZonas(!zonas)} />}
          {!cheia && <BotaoIcone icone={Focus} rotulo={foco ? 'Sair do modo foco (F)' : 'Modo foco: só o vídeo e a linha do tempo (F)'} aria-pressed={foco} ativo={foco} className={quad} onMouseDown={semRoubarFoco} onClick={() => setFoco(!foco)} />}
          <BotaoIcone icone={cheia ? Minimize : Maximize} rotulo={cheia ? 'Sair da tela cheia (Esc)' : 'Tela cheia'} className={quad} onMouseDown={semRoubarFoco} onClick={() => setCheia(!cheia)} />
        </>
      )}
    </div>
  )
}
