// O som que chegou do celular: a pessoa diz se entra como som ou como narração, no ponto em que o vídeo está. Aparece solto no
// editor ou dentro da janela "Mais vídeos"; depois de fechado, continua em Colocar, Som e Narração.
import { useEffect, useState } from 'react'
import { Mic, Music2, Volume2, X } from 'lucide-react'
import { useToast } from '../../../components/Toast'
import { Botao, BotaoIcone } from '../../../components/ui'
import { cx } from '../../../lib/formato'
import { useEditor } from '../editor'
import { mmssCurto } from '../nomes'
import { sonsCelular, useSonsCelular } from '../sonsCelular'
import type { SomCelular } from '../sonsCelular'
import { useChegando } from './chegando'
import { porSom } from './DoMeuPc'
import type { JeitoDoSom } from './DoMeuPc'

function usePor() {
  const ed = useEditor(), toast = useToast()
  const [indo, setIndo] = useState<string | null>(null)
  const por = async (s: SomCelular, jeito: JeitoDoSom, depois?: () => void) => {
    if (indo) return
    setIndo(s.caminho)
    try {
      const x = await sonsCelular.trazer(ed.id, s)
      if (!porSom(ed, x, jeito)) { toast.erro('Não há vídeo neste ponto.'); return }
      sonsCelular.tirar(ed.id, s.caminho)
      toast.ok(`${jeito === 'narracao' ? 'A narração' : 'O som'} entrou em ${mmssCurto(ed.relogio.t)}.`)
      depois?.()
    } catch (e) { toast.erro(e) } finally { setIndo(null) }
  }
  return { por, indo }
}

export function SonsDoCelular({ dentro }: { /** na janela "Mais vídeos" */ dentro?: boolean }) {
  const ed = useEditor()
  const l = useSonsCelular(ed.id).filter((s) => !s.visto), s = l[0], { por, indo } = usePor()
  const musica = useChegando(ed.id).some((x) => x.estado === 'pronta')
  // chegou: já vai para os arquivos do projeto. Se não der agora, tenta de novo quando a pessoa escolher
  useEffect(() => { for (const x of l) if (!x.x) void sonsCelular.trazer(ed.id, x).catch(() => {}) }, [l.length, ed.id]) // eslint-disable-line react-hooks/exhaustive-deps
  if (!s || (!dentro && musica)) return null
  const dedo = ed.largura === 'celular', alto = dedo ? '!h-11' : undefined
  return (
    <div role="status" data-som-celular className={cx('rounded-xl border border-linha2 bg-painel2', dedo && !dentro ? 'p-2' : 'p-3', dentro ? 'mt-3' : cx('fixed left-1/2 z-50 w-[min(420px,calc(100vw-24px))] -translate-x-1/2 animate-entra shadow-flutua', dedo ? 'top-[50px]' : 'bottom-6'))}>
      <div className="flex items-start gap-2.5">
        <Music2 className="mt-0.5 h-4 w-4 shrink-0 text-tl-musica" aria-hidden />
        <p className="min-w-0 flex-1 text-[13px] leading-[18px] text-texto [overflow-wrap:anywhere]"><b className="font-semibold">{s.nome}</b> chegou do celular. Entra em {mmssCurto(ed.relogio.t)} como:{l.length > 1 && <span className="text-texto2"> (mais {l.length - 1} depois deste)</span>}</p>
        <BotaoIcone icone={X} rotulo="Agora não" title="Agora não. Ele fica em Colocar, Som" className={cx('border border-linha/70', dedo && '!h-11 !w-11')} onClick={() => sonsCelular.fechar(ed.id, s.caminho)} />
      </div>
      <div className="mt-1.5 grid grid-cols-2 gap-2">
        <Botao tam="sm" icone={Volume2} className={alto} disabled={!!indo} onClick={() => void por(s, 'som')}>Pôr como som</Botao>
        <Botao tam="sm" icone={Mic} className={alto} disabled={!!indo} onClick={() => void por(s, 'narracao')}>Pôr como narração</Botao>
      </div>
    </div>
  )
}

/** Em Colocar, Som e Narração: os que chegaram do celular e ainda não entraram. */
export function BotoesDoCelular({ jeito, entrou }: { jeito: JeitoDoSom; entrou: () => void }) {
  const ed = useEditor(), l = useSonsCelular(ed.id), { por, indo } = usePor()
  if (!l.length) return null
  return (
    <div role="group" aria-label="Chegaram do celular" className="max-h-[150px] space-y-1.5 overflow-y-auto">
      {l.map((s) => <Botao key={s.caminho} tam="sm" icone={Music2} carregando={indo === s.caminho} className={cx('w-full !justify-start', ed.largura === 'celular' && '!h-11')} title={s.nome} onClick={() => void por(s, jeito, entrou)}><span className="min-w-0 truncate">Do celular: {s.nome}</span></Botao>)}
    </div>
  )
}
