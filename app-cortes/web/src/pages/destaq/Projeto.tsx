// O editor do Destaq Cut: monta a grade e põe cada parte no lugar. Quem faz cada parte são os arquivos ao lado.
import { useEffect, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { ChevronDown, ListChecks, MessageCircle, Mic, SlidersHorizontal } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { useTrilha } from '../../components/Layout'
import { Botao, ErroCarregar, Esqueleto } from '../../components/ui'
import { cx } from '../../lib/formato'
import { useGuardado } from '../../lib/guardado'
import { setasRadio } from '../../lib/teclado'
import { ProvedorEditor, useControle, useEditor } from './editor'
import type { AbaEditor } from './editor'
import { BarraTopo } from './BarraTopo'
import { Chat } from './Chat'
import { FaixaEstado, TelaSumiu } from './EstadosEditor'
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
  if (retrato.erroCodigo === 404) return <TelaSumiu />
  if (retrato.erro) return <div className="mx-auto max-w-[640px] p-6"><ErroCarregar titulo="Não consegui abrir este projeto" erro={retrato.erro} tentar={() => controle.abrir()} /></div>
  return (
    <div className="flex h-full flex-col gap-3 p-3" role="status" aria-label="Abrindo o projeto">
      <Esqueleto className="h-9 w-full" />
      <div className="flex min-h-0 flex-1 gap-3"><Esqueleto className="hidden w-[300px] min-[1280px]:block" /><Esqueleto className="flex-1" /><Esqueleto className="hidden w-[340px] min-[1000px]:block" /></div>
      <Esqueleto className="h-[200px] w-full" />
    </div>
  )
}

const ABAS: { id: AbaEditor; nome: string; icone: LucideIcon }[] = [
  { id: 'chat', nome: 'Chat', icone: MessageCircle }, { id: 'pedidos', nome: 'Pedidos', icone: ListChecks },
  { id: 'fala', nome: 'Fala', icone: Mic }, { id: 'ajustar', nome: 'Ajustar', icone: SlidersHorizontal },
]

function AbasEditor({ comChat, embaixo, aoTrocar }: { comChat: boolean; embaixo?: boolean; aoTrocar?: () => void }) {
  const { aba, setAba, projeto } = useEditor()
  const lista = comChat ? ABAS : ABAS.slice(1)
  const n = projeto.pedidos.filter((p) => p.estado !== 'desfeito').length
  const trocar = (a: AbaEditor) => { setAba(a); aoTrocar?.() }
  return (
    <div role="tablist" aria-label="Partes do editor" className={embaixo ? 'grid h-14 grid-cols-4' : 'flex h-10 shrink-0 items-center gap-1 border-b border-linha px-2'}>
      {lista.map((x) => {
        const ativa = x.id === aba
        return (
          <button key={x.id} type="button" role="tab" id={`dc-aba-${x.id}`} aria-selected={ativa} aria-controls={`dc-painel-${x.id}`} tabIndex={ativa ? 0 : -1}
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

function Grade() {
  const { largura, foco, aba, projeto, selecao } = useEditor()
  useAtalhosEditor()
  const [altura, setAltura] = useGuardado<number | null>('destaq-altura-linha', null)
  const [linhaAberta, setLinhaAberta] = useState(false)
  const grade = useRef<HTMLDivElement>(null)
  const celular = largura === 'celular', pc = largura === 'pc'
  useEffect(() => { if (!celular) setLinhaAberta(false) }, [celular])
  const vertical = projeto.formato === 'vertical'
  const emFoco = foco && !celular
  return (
    <div ref={grade} className="dc-grade" data-largura={largura} data-formato={projeto.formato} data-foco={emFoco || undefined} data-linha-aberta={(celular && linhaAberta) || undefined}
      style={{ ['--dc-ar' as string]: vertical ? '9 / 16' : '16 / 9', ['--dc-arn' as string]: vertical ? 0.5625 : 1.77778, ...(altura && !celular ? { ['--dc-linha' as string]: `${altura}px` } : {}) }}>
      <header className="dc-topo border-b border-linha bg-painel"><BarraTopo /></header>
      {pc && !emFoco && <section aria-label="Pedidos, fala e ajustes" className="dc-painel flex flex-col border-r border-linha bg-painel"><AbasEditor comChat={false} /><Painel aba={aba} /></section>}
      <section aria-label="Prévia do vídeo" className="dc-video flex flex-col bg-fundo">
        <FaixaEstado />
        <Previa />
        {celular && <MiniLinha aberta={linhaAberta} alternar={() => setLinhaAberta(!linhaAberta)} />}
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
          {celular && <div className="flex shrink-0 justify-end border-b border-linha px-2 py-1"><Botao variante="fantasma" icone={ChevronDown} className="h-11" onClick={() => setLinhaAberta(false)}>Voltar ao chat</Botao></div>}
          <LinhaFaixas />
        </section>
      )}
      {celular && <nav className="dc-abas border-t border-linha bg-painel pb-[env(safe-area-inset-bottom)]" aria-label="Partes do editor"><AbasEditor comChat embaixo aoTrocar={() => setLinhaAberta(false)} /></nav>}
      <span className="sr-only" role="status">{selecao ? 'Item escolhido. Os ajustes dele estão na aba Ajustar.' : ''}</span>
    </div>
  )
}

/** Alça entre a prévia e a linha do tempo: arrasta ou usa as setas; dois cliques voltam ao tamanho de fábrica. */
function Divisoria({ valor, mudar }: { valor: number | null; mudar: (v: number | null) => void }) {
  const ref = useRef<HTMLDivElement>(null)
  const prender = (v: number) => Math.round(Math.min(Math.max(v, 150), window.innerHeight * 0.6))
  const atual = () => valor ?? ref.current?.parentElement?.clientHeight ?? 240
  return (
    <div ref={ref} role="separator" aria-orientation="horizontal" aria-label="Altura da linha do tempo" tabIndex={0}
      aria-valuenow={valor ?? 240} aria-valuemin={150} aria-valuemax={600} title="Arraste para mudar a altura. Dois cliques: tamanho normal"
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
