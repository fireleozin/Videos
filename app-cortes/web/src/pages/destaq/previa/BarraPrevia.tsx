// A barra embaixo do vídeo: tocar, tempo, volume, áreas do TikTok, foco e tela cheia.
import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { ChevronDown, Eye, GanttChart, Maximize, Minimize, MoreHorizontal, Move, Pause, Play, Volume1, Volume2, VolumeX } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { Botao, BotaoIcone, Deslizante, Interruptor } from '../../../components/ui'
import { cx, mmss } from '../../../lib/formato'
import { Balao } from '../Balao'
import { useEditor } from '../editor'
import { Colocar } from '../Colocar'
import { AvisoBarra } from './AvisoBarra'
import type { Aviso } from './avisos'
import { SeloProtecoes } from '../EstadosEditor'
import { BotaoNome } from '../linha/BotaoNome'
import { mmssd } from '../nomes'

export const semRoubarFoco = (e: React.MouseEvent) => e.preventDefault()
const verdade = (botao: string) => `Cortes e legenda são de verdade; zoom, tremor e câmera lenta são aproximados. Para ver igual ao vídeo pronto, use "${botao}".`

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

/** O botão redondo do meio da barra: o mesmo no vídeo e no "Ver este momento". */
export function BotaoTocar({ tocando, rotulo, desligado, aoTocar }: { tocando: boolean; rotulo: string; desligado?: boolean; aoTocar: () => void }) {
  const { largura } = useEditor()
  return (
    <button type="button" aria-label={rotulo} title={rotulo} disabled={desligado} onMouseDown={semRoubarFoco} onClick={aoTocar}
      className={cx('inline-flex shrink-0 items-center justify-center rounded-full bg-texto text-fundo transition-[opacity,transform] hover:opacity-90 active:scale-[.97] disabled:opacity-40', largura === 'celular' ? 'h-11 w-11' : 'h-9 w-9')}>
      {tocando ? <Pause className="h-[18px] w-[18px] fill-current" aria-hidden /> : <Play className="ml-0.5 h-[18px] w-[18px] fill-current" aria-hidden />}
    </button>
  )
}

interface Props { volume: number; setVolume: (v: number) => void; zonas: boolean; setZonas: (v: boolean) => void; cheia: boolean; setCheia: (v: boolean) => void; aviso: Aviso | null }
export function BarraPrevia({ volume, setVolume, zonas, setZonas, cheia, setCheia, aviso }: Props) {
  const { relogio, edl, largura, projeto, foco, setFoco, verMomento, linhaAberta, abrirLinha, trechoEscolhido } = useEditor()
  const tocando = useTocando()
  const celular = largura === 'celular', vertical = projeto.formato === 'vertical', vazio = edl.total_final <= 0
  const quad = cx('border border-linha/70', celular && '!h-11 !w-11')
  const curto = celular && edl.total_final >= 600      // vídeo comprido no celular: sem os décimos, para caber
  const tempo = useRef<HTMLSpanElement>(null)
  useEffect(() => {
    let antes = ''
    return relogio.assinar((t) => { const x = curto ? mmss(Math.floor(t)) : mmssd(t); if (x !== antes && tempo.current) { antes = x; tempo.current.textContent = x } })
  }, [relogio, curto])
  const barraVolume = <Deslizante rotulo="Volume da prévia" valor={volume} min={0} max={100} passo={5} mudar={setVolume} />
  const Som = volume === 0 ? VolumeX : volume < 50 ? Volume1 : Volume2
  const Tocar = <BotaoTocar tocando={tocando} rotulo={tocando ? 'Pausar (Espaço)' : 'Tocar (Espaço)'} desligado={vazio} aoTocar={() => relogio.alternar()} />
  const Tempo = <span className={cx('num mx-1 whitespace-nowrap text-[13px] text-texto2', curto && 'min-w-0 shrink overflow-hidden')}><span ref={tempo} className="inline-block min-w-[44px] font-medium text-texto" />{celular ? <span data-total> / {mmss(edl.total_final)}</span> : <> / {mmssd(edl.total_final)}</>}</span>
  const conferir = { disabled: vazio, onClick: verMomento, title: 'Mostra 10 segundos com tudo pronto, igual ao vídeo final', 'aria-label': 'Conferir este momento' }
  const mover = () => { setCheia(false); window.dispatchEvent(new Event('destaq:mover-imagem')) }
  const tiktok = vertical && <Interruptor rotulo="Mostrar o que os botões do TikTok cobrem" ligado={zonas} mudar={setZonas} />
  if (celular) return (
    <div className="flex h-[52px] shrink-0 items-center gap-1.5 border-t border-linha bg-painel px-2" data-barra-previa>
      {Tocar}{Tempo}
      <span className="flex-1" />
      {aviso ? <AvisoBarra a={aviso} /> : trechoEscolhido && !linhaAberta ? <span className="dc-so-em-pe"><BotaoIcone icone={Move} rotulo="Mover a imagem" className={quad} onClick={mover} /></span> : !linhaAberta && <span className="dc-so-em-pe"><SeloProtecoes /></span>}
      <span className="dc-so-em-pe"><Botao tam="sm" icone={Eye} className="!h-11" {...conferir}>Conferir</Botao></span>
      <span className="dc-so-deitado"><BotaoNome icone={Eye} nome="Conferir" className={linhaAberta ? undefined : 'dc-so-com-lugar'} {...conferir} /></span>
      <BotaoBalao icone={MoreHorizontal} rotulo="Mais opções da prévia" classe={quad} largura={320}>
        <div className="space-y-4">
          {!linhaAberta && <div className="dc-so-apertado"><Botao tam="lg" icone={Eye} className="w-full" disabled={vazio} onClick={verMomento}>Conferir este momento</Botao></div>}
          {trechoEscolhido && <Botao tam="lg" icone={Move} className="w-full" onClick={mover}>Mover a imagem</Botao>}
          {barraVolume}
          {tiktok}
          <Botao tam="lg" icone={cheia ? Minimize : Maximize} className="w-full" onClick={() => setCheia(!cheia)}>{cheia ? 'Sair da tela cheia' : 'Ver em tela cheia'}</Botao>
          <p className="border-t border-linha pt-3 text-[13px] leading-5 text-texto2">{verdade('Conferir')}</p>
        </div>
      </BotaoBalao>
      {linhaAberta ? <BotaoIcone icone={ChevronDown} rotulo="Fechar a linha do tempo" aria-expanded className={quad} onClick={() => abrirLinha(false)} />
        : <span className="dc-so-deitado"><Colocar /><BotaoNome icone={GanttChart} nome="Editar" aria-label="Editar: abrir a linha do tempo" aria-expanded={false} onClick={() => abrirLinha(true)} /></span>}
    </div>
  )
  return (
    <div className="grid h-11 shrink-0 grid-cols-[1fr_auto_1fr] items-center gap-2 border-t border-linha bg-painel px-2" data-barra-previa>
      <div className="flex min-w-0 items-center gap-1">{Tempo}{aviso ? <AvisoBarra a={aviso} /> : largura !== 'pc' && <SeloProtecoes />}</div>
      {Tocar}
      <div className="flex items-center justify-end gap-1">
        {trechoEscolhido && <Botao tam="sm" icone={Move} title="Escolhe que parte da filmagem aparece neste pedaço" onMouseDown={semRoubarFoco} onClick={mover}>Mover a imagem</Botao>}
        <BotaoBalao icone={Som} rotulo={volume === 0 ? 'Volume da prévia: sem som' : 'Volume da prévia'} classe={quad} largura={240}>{barraVolume}</BotaoBalao>
        <BotaoBalao icone={MoreHorizontal} rotulo="Mais opções da prévia" classe={quad} largura={320}>
          <div className="space-y-4">
            {tiktok}
            {!cheia && <Interruptor rotulo="Modo foco: só o vídeo e a linha do tempo (F)" ligado={foco} mudar={setFoco} />}
            <p className="border-t border-linha pt-3 text-[13px] leading-5 text-texto2">{verdade('Ver este momento')}</p>
          </div>
        </BotaoBalao>
        <BotaoIcone icone={cheia ? Minimize : Maximize} rotulo={cheia ? 'Sair da tela cheia (Esc)' : 'Tela cheia'} className={quad} onMouseDown={semRoubarFoco} onClick={() => setCheia(!cheia)} />
      </div>
    </div>
  )
}
