import { useCallback, useRef, useState } from 'react'
import type { Edicao, VideoLote } from '../../../api/types'
import '../../../api/legendaApi'
import { Botao, Modal } from '../../../components/ui'
import { LegendaCorte } from './LegendaCorte'
import { PlayerCorte } from './PlayerCorte'
import type { ControlePlayer } from './PlayerCorte'

/** E1 (1.6.2) na edição completa: a mesma aba "Legenda" do editor do corte, numa janela com o player das cenas. */
export function LegendaEdicao({ fechar, e, loteId, videos, mudar, aoGerar, osDois, semOriginais }: {
  fechar: () => void
  e: Edicao
  loteId: string
  videos: VideoLote[]
  mudar: (fn: (x: Edicao) => void) => void
  aoGerar: () => void
  osDois?: boolean
  semOriginais?: boolean
}) {
  const [tempo, setTempo] = useState(0)
  const player = useRef<ControlePlayer>(null)
  const ir = useCallback((tc: number) => { player.current?.pausar(); player.current?.ir(tc) }, [])
  return (
    <Modal aberto fechar={fechar} largura="max-w-[1180px]" semPadding titulo="Corrigir a legenda do vídeo">
      <div className="grid grid-cols-1 gap-4 p-4 md:grid-cols-[minmax(0,420px)_minmax(0,1fr)]">
        <div className="min-w-0 space-y-2 md:sticky md:top-0 md:self-start">
          <PlayerCorte ref={player} loteId={loteId} videos={videos} trechos={e.trechos} tempo={tempo} mudarTempo={setTempo} />
          <p className="text-[12px] leading-[18px] text-texto3">Aqui toca o vídeo original, cena por cena. A legenda nova aparece no vídeo depois de gerar de novo.</p>
        </div>
        <div className="min-w-0">
          <LegendaCorte item={e} loteId={loteId} mudar={(fn) => mudar((x) => fn(x))} tempo={tempo} ir={ir}
            tocar={(de, ate) => player.current?.tocar(de, ate)} aoGerar={aoGerar} gerando={e.previa_estado === 'gerando'}
            osDois={osDois} semOriginais={semOriginais} />
        </div>
      </div>
      <div className="flex justify-end border-t border-linha bg-painel px-4 py-3">
        <Botao variante="primario" onClick={fechar}>Pronto</Botao>
      </div>
    </Modal>
  )
}
