// O editor do Destaq Cut: monta a grade e põe cada parte no lugar. Quem faz cada parte são os arquivos ao lado.
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { Captions, ListChecks, MessageCircle, SlidersHorizontal } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { useTrilha } from '../../components/Layout'
import { Esqueleto } from '../../components/ui'
import { cx } from '../../lib/formato'
import { useGuardado } from '../../lib/guardado'
import { useAvisoSairSemSalvar } from '../../lib/sairSemSalvar'
import { setasRadio } from '../../lib/teclado'
import { ProvedorEditor, useControle, useEditor } from './editor'
import type { AbaEditor } from './editor'
import { AcrescentarVideos } from './AcrescentarVideos'
import { BarraTopo } from './BarraTopo'
import { Chat } from './Chat'
import { contarPedidos } from './chat/pedidos'
import { FaixaEstado, TelaNaoAbriu, TelaSumiu } from './EstadosEditor'
import { LinhaFaixas } from './LinhaFaixas'
import { MiniLinha } from './MiniLinha'
import { OQueEuPedi } from './OQueEuPedi'
import { PainelFala } from './PainelFala'
import { PainelItem } from './PainelItem'
import { Previa } from './Previa'
import { useAtalhosEditor } from './useAtalhosEditor'
import './destaq.css'

export default function ProjetoDestaq() {
  const { id = '' } = useParams()
  return <Aberto key={id} id={id} />
}

function Aberto({ id }: { id: string }) {
  const [controle, retrato] = useControle(id)
  useTrilha([{ rotulo: 'Destaq Cut', para: '/destaq-cut' }, { rotulo: retrato.projeto?.nome ?? 'Projeto' }])
  if (retrato.projeto) return <ProvedorEditor controle={controle} retrato={{ ...retrato, projeto: retrato.projeto }}><Grade /></ProvedorEditor>
  if (retrato.erroCodigo === 404) return <TelaSumiu reabrir={() => void controle.abrir()} />
  if (retrato.erro) return <TelaNaoAbriu erro={retrato.erro} fechado={retrato.erroCodigo === 0} guardadas={controle.guardadas()} tentar={() => void controle.abrir()} />
  return (
    <div className="flex h-full flex-col gap-3 p-3" role="status" aria-label="Abrindo o projeto">
      <Esqueleto className="h-9 w-full" />
      <div className="flex min-h-0 flex-1 gap-3"><Esqueleto className="hidden w-[300px] min-[1280px]:block" /><Esqueleto className="flex-1" /><Esqueleto className="hidden w-[340px] min-[1000px]:block" /></div>
      <Esqueleto className="h-[150px] w-full" />
    </div>
  )
}

const ABAS: { id: AbaEditor; nome: string; icone: LucideIcon }[] = [
  { id: 'chat', nome: 'Chat', icone: MessageCircle }, { id: 'pedidos', nome: 'Pedidos', icone: ListChecks },
  { id: 'fala', nome: 'Fala', icone: Captions }, { id: 'ajustar', nome: 'Ajustar', icone: SlidersHorizontal },
]

function AbasEditor({ comChat, embaixo }: { comChat: boolean; embaixo?: boolean }) {
  const { aba, setAba, projeto, linhaAberta, abrirLinha } = useEditor()
  const lista = comChat ? ABAS : ABAS.slice(1)
  const n = contarPedidos(projeto)
  const trocar = (a: AbaEditor) => { setAba(a); abrirLinha(false) }
  return (
    <div role="tablist" aria-label="Partes do editor" className={embaixo ? 'grid h-14 grid-cols-4' : 'flex h-10 shrink-0 items-center gap-1 border-b border-linha px-2'}>
      {lista.map((x) => {
        const ativa = x.id === aba && !linhaAberta      // com a linha do tempo no lugar delas, nenhuma está aberta
        return (
          <button key={x.id} type="button" role="tab" id={`dc-aba-${x.id}`} aria-selected={ativa} aria-controls={`dc-painel-${x.id}`} tabIndex={x.id === aba ? 0 : -1}
            onClick={() => trocar(x.id)}
            onKeyDown={(e) => {
              setasRadio(e, lista.map((y) => y.id), aba, trocar)
              if (e.defaultPrevented) setTimeout(() => document.querySelector<HTMLElement>('[role="tab"][aria-selected="true"]')?.focus(), 0)
            }}
            className={cx('transition-colors', embaixo ? 'flex flex-col items-center justify-center gap-0.5 text-[12px] font-medium' : 'inline-flex h-8 items-center gap-1.5 whitespace-nowrap rounded-lg px-2.5 text-[13px] font-medium',
              ativa ? cx('text-texto', !embaixo && 'bg-painel3 shadow-[inset_0_0_0_1px_rgb(var(--linha2))]') : 'text-texto2 hover:text-texto', !ativa && !embaixo && 'hover:bg-painel2')}>
            {embaixo && <span className={cx('flex h-6 w-12 items-center justify-center rounded-full', ativa && 'bg-painel3 shadow-[inset_0_0_0_1px_rgb(var(--primario-borda))]')}><x.icone className="h-[18px] w-[18px]" aria-hidden /></span>}
            <span>{x.nome}{x.id === 'pedidos' && n > 0 && <span className="num text-texto2"> {n}</span>}</span>
          </button>
        )
      })}
    </div>
  )
}

function Painel({ aba }: { aba: AbaEditor }) {
  return (
    <div role="tabpanel" id={`dc-painel-${aba}`} aria-labelledby={`dc-aba-${aba}`} className="flex min-h-0 flex-1 flex-col">
      {aba === 'pedidos' ? <OQueEuPedi /> : aba === 'fala' ? <PainelFala /> : aba === 'ajustar' ? <PainelItem /> : null}
    </div>
  )
}

/** px da linha do tempo só com Vídeo e Fala: a barra dela, a régua, as duas faixas e a rolagem */
const ALTURA_VAZIA = 146, LINHA_MIN = 120

/** Celular: o teclado abriu? A janela encolheu (na mesma largura) com alguém escrevendo; volta quando ela cresce de novo. A barra
 *  de endereço que entra e sai é bem menor que isso. */
function useTeclado(): boolean {
  const [aberto, setAberto] = useState(false)
  useEffect(() => {
    let larg = window.innerWidth, alto = window.innerHeight
    const f = () => {
      if (window.innerWidth !== larg) { larg = window.innerWidth; alto = 0 }
      alto = Math.max(alto, window.innerHeight)
      const encolheu = window.innerHeight < alto - 120
      setAberto((x) => encolheu && (x || !!document.activeElement?.matches('input, textarea')))
    }
    window.addEventListener('resize', f)
    return () => window.removeEventListener('resize', f)
  }, [])
  return aberto
}

function Grade() {
  const { largura, foco, aba, projeto, selecao, linhaAberta, abrirLinha, semGuarda, pendentes, salvar } = useEditor()
  useAtalhosEditor()
  useAvisoSairSemSalvar(semGuarda && pendentes > 0 && (salvar === 'esperando_app' || salvar === 'erro'))
  const teclado = useTeclado()
  const [altura, setAltura] = useGuardado<number | null>('destaq-altura-linha', null)
  const grade = useRef<HTMLDivElement>(null)
  // a linha do tempo nasce com Vídeo e Fala e cresce com o que entra. O CSS para em 40% da janela, ou antes, quando o vídeo chegaria
  // ao menor tamanho dele: dali em diante ela rola por dentro. Quem puxa a divisória manda
  const [quer, setQuer] = useState(0)
  const contar = useCallback((faixas: number, filas: number) => setQuer(faixas ? ALTURA_VAZIA + filas * 26 + faixas * 3 : 0), [])
  // a largura do editor: com o vídeo deitado, é ela que diz a altura que o vídeo usa
  useLayoutEffect(() => {
    const el = grade.current!, medir = () => el.style.setProperty('--dc-larg', `${el.clientWidth}px`)
    const ob = new ResizeObserver(medir)
    ob.observe(el); medir()
    return () => ob.disconnect()
  }, [])
  const celular = largura === 'celular', pc = largura === 'pc'
  const vertical = projeto.formato === 'vertical'
  const emFoco = foco && !celular
  return (
    <div ref={grade} className="dc-grade" data-largura={largura} data-aba={aba} data-formato={projeto.formato} data-foco={emFoco || undefined} data-teclado={(celular && teclado) || undefined} data-linha-aberta={(celular && linhaAberta) || undefined}
      style={{ ['--dc-ar' as string]: vertical ? '9 / 16' : '16 / 9', ['--dc-arn' as string]: vertical ? 0.5625 : 1.77778, ['--dc-quer' as string]: `${quer}px`, ...(altura && !celular ? { ['--dc-linha' as string]: `clamp(${LINHA_MIN}px, ${altura}px, 60vh)` } : {}) }}>
      <header className={cx('dc-topo border-b border-linha bg-painel', celular && 'dc-toque')}><BarraTopo /></header>
      {pc && !emFoco && <section aria-label="Pedidos, fala e ajustes" className="dc-painel flex flex-col border-r border-linha bg-painel"><AbasEditor comChat={false} /><Painel aba={aba} /></section>}
      <section aria-label="Prévia do vídeo" className={cx('dc-video flex flex-col bg-fundo', celular && 'dc-toque')}>
        <FaixaEstado />
        <Previa />
        {celular && !linhaAberta && <div className="dc-mini shrink-0"><MiniLinha alternar={() => abrirLinha(true)} /></div>}
      </section>
      {/* o chat fica sempre montado: o que foi digitado não se perde ao trocar de aba, entrar no foco ou girar o celular */}
      <section aria-label="Chat e painéis" className={cx('dc-chat flex flex-col bg-painel', !celular && 'border-l border-linha')} hidden={emFoco} style={emFoco ? { display: 'none' } : undefined}>
        {largura === 'medio' && <AbasEditor comChat />}
        <div role={pc ? undefined : 'tabpanel'} id="dc-painel-chat" className="flex min-h-0 flex-1 flex-col" style={!pc && aba !== 'chat' ? { display: 'none' } : undefined}><Chat /></div>
        {!pc && aba !== 'chat' && <Painel aba={aba} />}
      </section>
      {(!celular || linhaAberta) && (
        <section aria-label="Linha do tempo" className="dc-linha relative flex flex-col border-t border-linha bg-tl-fundo">
          {!celular && <Divisoria valor={altura} mudar={setAltura} />}
          <LinhaFaixas aoContar={contar} />
        </section>
      )}
      {celular && <nav className="dc-abas border-t border-linha bg-painel pb-[env(safe-area-inset-bottom)]" aria-label="Partes do editor"><AbasEditor comChat embaixo /></nav>}
      <AcrescentarVideos />
      <span className="sr-only" role="status">{selecao ? 'Item escolhido. Os ajustes dele estão na aba Ajustar.' : ''}</span>
    </div>
  )
}

/** Alça entre a prévia e a linha do tempo: arrasta ou usa as setas; dois cliques voltam ao tamanho de fábrica. */
function Divisoria({ valor, mudar }: { valor: number | null; mudar: (v: number | null) => void }) {
  const ref = useRef<HTMLDivElement>(null)
  const prender = (v: number) => Math.round(Math.max(LINHA_MIN, Math.min(v, window.innerHeight * 0.6)))
  // a guardada pode ser de uma janela maior: vale a altura que está na tela
  const atual = () => ref.current?.parentElement?.clientHeight ?? valor ?? 150
  return (
    <div ref={ref} role="separator" aria-orientation="horizontal" aria-label="Altura da linha do tempo" tabIndex={0}
      aria-valuenow={valor ?? 150} aria-valuemin={LINHA_MIN} aria-valuemax={Math.round(window.innerHeight * 0.6)} title="Arraste para mudar a altura. Dois cliques: tamanho normal"
      className="group absolute inset-x-0 -top-1.5 z-20 flex h-3 cursor-row-resize touch-none items-center justify-center"
      onDoubleClick={() => mudar(null)}
      onKeyDown={(e) => { const d = e.key === 'ArrowUp' ? 20 : e.key === 'ArrowDown' ? -20 : 0; if (d) { e.preventDefault(); mudar(prender(atual() + d)) } }}
      onPointerDown={(e) => {
        const el = e.currentTarget, y0 = e.clientY, h0 = atual(), grade = el.closest<HTMLElement>('.dc-grade')!
        let h = h0
        el.setPointerCapture(e.pointerId)
        const mover = (x: PointerEvent) => { h = prender(h0 + y0 - x.clientY); grade.style.setProperty('--dc-linha', `${h}px`) }
        const fim = () => { el.removeEventListener('pointermove', mover); el.removeEventListener('pointerup', fim); el.removeEventListener('pointercancel', fim); if (h !== h0) mudar(h) }
        el.addEventListener('pointermove', mover); el.addEventListener('pointerup', fim); el.addEventListener('pointercancel', fim)
      }}>
      <span className="h-1 w-10 rounded-full bg-linha2 opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100" aria-hidden />
    </div>
  )
}
