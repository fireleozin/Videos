import { useCallback, useEffect, useRef, useState } from 'react'
import { Captions, EyeOff, RefreshCw, Scissors, Sparkles } from 'lucide-react'
import type { Corte, VideoLote } from '../../../api/types'
import { Abas, Botao, Modal } from '../../../components/ui'
import { AjusteTrechos } from './AjusteTrechos'
import { DesfoqueCorte } from './DesfoqueCorte'
import { EfeitosCorte } from './EfeitosCorte'
import { LegendaCorte } from './LegendaCorte'
import { ExtrasDoCorte } from '../../../components/ExtrasCorte'
import { Interruptor } from '../../../components/ui'
import { PlayerCorte } from './PlayerCorte'
import type { ControlePlayer } from './PlayerCorte'
import { blocos, resumoEditor, totalDe } from './tempoCorte'
import type { PadraoPlacas } from '../../../lib/placas'

export type AbaEditor = 'tempo' | 'legenda' | 'efeitos' | 'desfoque'
const ABAS: { id: AbaEditor; nome: string; icone: typeof Scissors }[] = [
  { id: 'tempo', nome: 'Início e fim', icone: Scissors },
  { id: 'legenda', nome: 'Legenda', icone: Captions },
  { id: 'efeitos', nome: 'Efeitos', icone: Sparkles },
  { id: 'desfoque', nome: 'Desfoque', icone: EyeOff },
]

/** Editor de um corte (1.6.0): arrastar início/fim (E1), camadas de efeito com linha do tempo (E2) e desfoque à mão
 *  com as placas (H5/P14). Tudo é salvo sozinho no plano, como o resto da revisão, e nada mexe no vídeo original. */
export function EditorCorte({ aberto, fechar, c, rotulo, loteId, videos, mudar, aoPrevia, aba: abaInicial = 'tempo', semOriginais, placas, motorista = false }: {
  aberto: boolean
  fechar: () => void
  c: Corte
  rotulo: string
  loteId: string
  videos: VideoLote[]
  mudar: (fn: (c: Corte) => void) => void
  aoPrevia: () => void
  aba?: AbaEditor
  semOriginais?: boolean
  /** o que vale para as placas neste lote (a escolha do Estúdio vence a do canal) */
  placas?: PadraoPlacas
  motorista?: boolean
}) {
  const [aba, setAba] = useState<AbaEditor>(abaInicial)
  useEffect(() => { if (aberto) setAba(abaInicial) }, [aberto, abaInicial])
  const [tempo, setTempo] = useState(0)
  const player = useRef<ControlePlayer>(null)
  const total = totalDe(blocos(c.trechos))
  useEffect(() => { if (tempo > total) setTempo(total) }, [total, tempo])
  const ir = useCallback((tc: number) => { player.current?.pausar(); player.current?.ir(tc) }, [])
  const resumo = resumoEditor(c, placas)

  return (
    <Modal aberto={aberto} fechar={fechar} largura="max-w-[1240px]" semPadding
      titulo={<span className="flex min-w-0 items-baseline gap-2"><span>Editar o corte {rotulo}</span>
        <span className="truncate text-[13px] font-normal text-texto3">{c.titulo_gancho}</span></span>}>
      <div className="flex min-h-0 flex-col">
        <div className="relative isolate grid min-h-0 grid-cols-1 gap-4 p-4 md:grid-cols-[minmax(0,380px)_minmax(0,1fr)] lg:grid-cols-[minmax(0,420px)_minmax(0,1fr)]">
          <div className="min-w-0 space-y-2 md:sticky md:top-0 md:self-start">
            <PlayerCorte ref={player} loteId={loteId} videos={videos} trechos={c.trechos} tempo={tempo} mudarTempo={setTempo} />
            <p className="text-[12px] leading-[18px] text-texto3">
              Aqui toca o vídeo original, trecho por trecho, para achar o ponto certo. Os efeitos, o desfoque e a legenda nova aparecem na prévia
              {semOriginais ? '' : ' (“Atualizar prévia”, uns 15 s)'}.
            </p>
          </div>
          <div className="min-w-0">
            <Abas abas={ABAS} valor={aba} mudar={setAba} rotulo="Partes do editor" idBase={`editor-${c.id}`} className="mb-3" />
            <div role="tabpanel" id={`editor-${c.id}-painel-${aba}`} aria-labelledby={`editor-${c.id}-${aba}`}>
              {aba === 'tempo' && <AjusteTrechos c={c} loteId={loteId} videos={videos} mudar={mudar}
                aoOuvir={(de, ate) => player.current?.tocar(de, ate)} />}
              {aba === 'legenda' && (
                <LegendaCorte item={c} loteId={loteId} mudar={(fn) => mudar((x) => fn(x))} tempo={tempo} ir={ir}
                  tocar={(de, ate) => player.current?.tocar(de, ate)} semOriginais={semOriginais} />
              )}
              {aba === 'efeitos' && (
                <>
                  {/* o único lugar dos efeitos: os prontos (som, overlay, animação) e os da linha do tempo */}
                  <div className="-mt-3 mb-3"><ExtrasDoCorte c={c} mudar={mudar} titulo="Animações que o app encaixa sozinho"
                    vazio="Nenhuma ainda. “R$ subindo”, seta, círculo, sininho, moldura REC, som de efeito… O app escolhe a hora (dá para mudar). Para pôr num ponto exato, use os botões abaixo." /></div>
                  <EfeitosCorte c={c} loteId={loteId} videos={videos} tempo={tempo} ir={ir} mudar={mudar} />
                </>
              )}
              {aba === 'desfoque' && (
                <>
                  <div className="mb-3 rounded-xl border border-linha px-3.5 py-1">
                    <Interruptor compacto ligado={c.desfocar} mudar={(v) => mudar((x) => { x.desfocar = v })} rotulo="Desfocar outras pessoas"
                      descricao={`Desfoca os rostos de quem não é você no vídeo final. Desligue ${motorista ? 'nas cenas encenadas e ' : ''}com convidados.`} />
                  </div>
                  <DesfoqueCorte c={c} loteId={loteId} videos={videos} tempo={tempo} ir={ir} mudar={mudar} placasLote={placas} motorista={motorista} />
                </>
              )}
            </div>
          </div>
        </div>
        <div className="sticky bottom-0 z-40 flex flex-wrap items-center justify-between gap-3 rounded-b-2xl border-t border-linha bg-painel px-4 py-3">
          <span className="text-[13px] text-texto2">{resumo ? `${resumo} · ` : ''}<span className="text-texto3">Salvo sozinho. O original nunca é mexido.</span></span>
          <span className="flex gap-2">
            <Botao icone={RefreshCw} disabled={c.previa_estado === 'gerando' || semOriginais} carregando={c.previa_estado === 'gerando'}
              onClick={aoPrevia} title="Gera a prévia com os tempos, os efeitos e o desfoque de agora">Atualizar prévia</Botao>
            <Botao variante="primario" onClick={fechar}>Pronto</Botao>
          </span>
        </div>
      </div>
    </Modal>
  )
}
