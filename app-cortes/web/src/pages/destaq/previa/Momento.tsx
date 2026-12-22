// "Ver este momento": 10 segundos feitos de verdade, no mesmo quadro da prévia.
import { useCallback, useEffect, useRef, useState } from 'react'
import { AlertTriangle, ArrowLeft, BadgeCheck, Eye, RotateCcw, X } from 'lucide-react'
import { Barra, Botao, Selo } from '../../../components/ui'
import { cx } from '../../../lib/formato'
import { useEditor } from '../editor'
import { mmssd } from '../nomes'
import { BotaoTocar, semRoubarFoco } from './BarraPrevia'

export interface EstadoMomento {
  situacao: 'fazendo' | 'pronta' | 'sem_video' | 'erro'
  pct: number; dur: number; url: string; mensagem: string
  video: React.RefObject<HTMLVideoElement>; tocando: boolean; setTocando: (v: boolean) => void
  alternar: () => void; deNovo: () => void; falhou: () => void
}

/** `janela` fica com o resultado do pedido anterior até o novo começar: só vale o que chegou depois de pedir. */
export function useMomento(): EstadoMomento | null {
  const { momento, janela, verMomento } = useEditor()
  const [antiga, setAntiga] = useState<{ g: number | undefined; em: number }>({ g: undefined, em: 0 })
  const [vez, setVez] = useState(0)
  const [ruim, setRuim] = useState(false)
  const [tocando, setTocando] = useState(false)
  const video = useRef<HTMLVideoElement>(null)
  const j = useRef(janela)
  j.current = janela
  const [aberto, setAberto] = useState(false)
  if (momento !== aberto) {      // abriu agora: anota o que já estava lá antes de desenhar
    setAberto(momento)
    if (momento) { setAntiga({ g: janela?.geracao, em: Date.now() }); setRuim(false) }
  }
  // o app pode devolver o mesmo resultado, já pronto, sem fazer outro
  useEffect(() => {
    if (!momento) return
    const t = setTimeout(() => setVez((v) => v + 1), 1600)
    return () => clearTimeout(t)
  }, [momento, antiga])
  const alternar = useCallback(() => {
    const v = video.current
    if (!v) return
    if (v.paused) void v.play().catch(() => undefined); else v.pause()
  }, [])
  const deNovo = useCallback(() => { setAntiga({ g: j.current?.geracao, em: Date.now() }); setRuim(false); verMomento() }, [verMomento])
  const falhou = useCallback(() => setRuim(true), [])
  void vez
  if (!momento) return null
  const vale = janela && (janela.geracao !== antiga.g || Date.now() - antiga.em > 1500) ? janela : null
  const pr = vale?.progresso ?? 0
  const dur = vale?.ate !== undefined && vale.de !== undefined ? vale.ate - vale.de : 10
  return {
    situacao: ruim || vale?.estado === 'erro' ? 'erro' : vale?.estado !== 'pronta' ? 'fazendo' : vale.url ? 'pronta' : 'sem_video',
    pct: Math.round(Math.min(100, pr > 1 ? pr : pr * 100)), dur: Math.max(1, Math.round(dur)), url: vale?.url ?? '', mensagem: vale?.mensagem ?? '',
    video, tocando, setTocando, alternar, deNovo, falhou,
  }
}

export function QuadroMomento({ m, volume }: { m: EstadoMomento; volume: number }) {
  const { largura } = useEditor()
  const alto = largura === 'celular' ? '!h-11' : undefined
  useEffect(() => { if (m.video.current) m.video.current.volume = volume / 100 }, [m.situacao, m.video, volume])
  return (
    <div className="absolute inset-0 z-30" data-momento={m.situacao} onClick={(e) => e.stopPropagation()}>
      {m.situacao === 'pronta' ? (
        <>
          <video ref={m.video} src={m.url} autoPlay playsInline className="bg-black" style={{ objectFit: 'contain' }} onClick={m.alternar}
            onPlay={() => m.setTocando(true)} onPause={() => m.setTocando(false)} onEnded={() => m.setTocando(false)} onError={m.falhou} />
          <Selo cor="verde" icone={BadgeCheck} className="absolute left-2 top-2 !bg-painel">De verdade</Selo>
        </>
      ) : (
        <div className="flex h-full flex-col items-center justify-center gap-3 bg-painel/90 px-4 text-center" role="status">
          {m.situacao === 'fazendo' && (
            <>
              <Eye className="h-6 w-6 text-texto2" aria-hidden />
              <p className="text-[13px] leading-5 text-texto">{m.mensagem ? `${m.mensagem} ` : `Preparando ${m.dur === 1 ? '1 segundo' : `${m.dur} segundos`} de verdade… `}<span className="num font-medium">{m.pct}%</span></p>
              <Barra valor={m.pct / 100} className="w-full max-w-[180px]" />
            </>
          )}
          {m.situacao === 'sem_video' && <p className="text-[13px] leading-5 text-texto">Este é um projeto de exemplo, sem vídeo de verdade. No seu, aqui tocam {m.dur} segundos prontos.</p>}
          {m.situacao === 'erro' && (
            <>
              <AlertTriangle className="h-6 w-6 text-atencao" aria-hidden />
              <p className="text-[13px] leading-5 text-texto">{m.mensagem || 'Não consegui preparar este momento. Tente de novo.'}</p>
              <Botao tam="sm" icone={RotateCcw} className={alto} onClick={m.deNovo}>Tentar de novo</Botao>
            </>
          )}
        </div>
      )}
    </div>
  )
}

/** No lugar da barra de sempre, enquanto o momento está aberto. */
export function BarraMomento({ m }: { m: EstadoMomento }) {
  const { largura, fecharMomento } = useEditor()
  const celular = largura === 'celular'
  const tempo = useRef<HTMLSpanElement>(null)
  useEffect(() => {
    const v = m.video.current
    if (m.situacao !== 'pronta' || !v) return
    const f = () => { if (tempo.current) tempo.current.textContent = `${mmssd(v.currentTime)} / ${mmssd(v.duration || m.dur)}` }
    f()
    v.addEventListener('timeupdate', f); v.addEventListener('loadedmetadata', f)
    return () => { v.removeEventListener('timeupdate', f); v.removeEventListener('loadedmetadata', f) }
  }, [m.situacao, m.url, m.video, m.dur])
  // as mesmas três partes da barra de sempre: o botão de tocar não sai do lugar
  return (
    <div className={cx('shrink-0 items-center border-t border-linha bg-painel px-2', celular ? 'flex h-[52px] gap-1.5' : 'grid h-11 grid-cols-[1fr_auto_1fr] gap-2')} data-barra-previa>
      <span ref={tempo} className={cx('num mx-1 text-[13px] text-texto2', celular && 'order-2 flex-1')}>{m.situacao === 'pronta' ? '' : celular ? 'Conferir' : 'Ver este momento'}</span>
      <BotaoTocar tocando={m.tocando} rotulo={m.situacao === 'pronta' && !m.tocando ? 'Tocar de novo' : m.tocando ? 'Pausar' : 'Tocar'} desligado={m.situacao !== 'pronta'} aoTocar={m.alternar} />
      <Botao tam="sm" icone={m.situacao === 'fazendo' ? X : ArrowLeft} className={celular ? 'order-3 !h-11' : 'justify-self-end'} onMouseDown={semRoubarFoco} onClick={fecharMomento}>{m.situacao === 'fazendo' ? 'Cancelar' : 'Voltar'}</Botao>
    </div>
  )
}
