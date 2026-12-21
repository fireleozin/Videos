// "Gerar vídeo": o botão da barra e o painel curto que ele abre. Enquanto gera, o botão mostra o andamento e dá para
// continuar mexendo; pronto, leva a Prontos e a Publicar.
import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { AlertTriangle, CheckCircle2, Clock, Eye, Moon, RotateCcw, Send, Smartphone, Tv, Wand2 } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { apiDestaq } from '../../api/destaq'
import { useOferecerAbrirComWindows } from '../../components/FilaNoite'
import { useToast } from '../../components/Toast'
import { Aviso, Barra, Botao } from '../../components/ui'
import { useCanais } from '../../lib/contexto'
import { cx, faltam } from '../../lib/formato'
import type { ControleProjeto } from '../../lib/destaq/controle'
import type { EstadoRender } from '../../api/tiposDestaq'
import { Balao } from './Balao'
import { useEditor } from './editor'
import { BotaoReligar } from './EstadosEditor'
import { duracao, nomeItem } from './nomes'

type Situacao = 'nada' | 'fila' | 'gerando' | 'erro' | 'pronto' | 'antigo'
function situacao(render: EstadoRender | null, rev: number, gerada: number | null): Situacao {
  if (render?.estado === 'gerando' || render?.estado === 'fila') return render.estado
  if (render?.estado === 'erro') return 'erro'
  const da = gerada ?? (render?.estado === 'pronto' ? render.rev ?? rev : null)
  return da === null ? 'nada' : da < rev ? 'antigo' : 'pronto'
}
/** espera as últimas mudanças chegarem ao app: o vídeo tem de sair com elas */
function tudoSalvo(c: ControleProjeto): Promise<boolean> {
  const ok = () => c.ler().salvar === 'salvo' && !c.ler().pendentes
  if (ok()) return Promise.resolve(true)
  return new Promise((res) => {
    const t = setTimeout(() => { sair(); res(false) }, 8000)
    const sair = c.assinar(() => { if (ok()) { clearTimeout(t); sair(); res(true) } })
  })
}

export function BotaoGerar() {
  const { projeto, render, controle, largura } = useEditor()
  const toast = useToast()
  const ancora = useRef<HTMLSpanElement>(null)
  const [aberto, setAberto] = useState(false)
  const celular = largura === 'celular'
  const s = situacao(render, projeto.rev, projeto.rev_gerada)
  const pct = Math.min(99, Math.floor((render?.progresso ?? 0) * 100))

  // ao abrir o projeto, a tela ainda não sabe se há um vídeo sendo gerado
  useEffect(() => { void controle.consultar() }, [controle])
  useEffect(() => {
    const abrir = () => setAberto(true)
    window.addEventListener('destaq:gerar', abrir)
    return () => window.removeEventListener('destaq:gerar', abrir)
  }, [])
  const antes = useRef(render?.estado)
  const comPainel = useRef(aberto)          // com o painel aberto, ele mesmo conta: sem aviso por cima
  comPainel.current = aberto
  useEffect(() => {
    const acabou = antes.current === 'gerando' && !comPainel.current
    if (acabou && render?.estado === 'pronto') toast.ok('Vídeo pronto. Está em Prontos e em Publicar.')
    if (acabou && render?.estado === 'erro') toast.erro('O vídeo não saiu. Clique em "Não gerou" para ver o motivo.')
    antes.current = render?.estado
  }, [render?.estado, toast])

  const cara: Record<Situacao, { rotulo: string; icone?: LucideIcon; cor?: string; principal?: boolean }> = {
    nada: { rotulo: celular ? 'Gerar' : 'Gerar vídeo', principal: true },
    antigo: { rotulo: celular ? 'Gerar' : 'Gerar de novo', principal: true },
    fila: { rotulo: 'Na fila', icone: Clock },
    gerando: { rotulo: celular ? `${pct}%` : `Gerando ${pct}%` },
    pronto: { rotulo: celular ? 'Pronto' : 'Vídeo pronto', icone: CheckCircle2, cor: '[&>svg]:text-sucesso' },
    erro: { rotulo: 'Não gerou', icone: AlertTriangle, cor: '[&>svg]:text-erro' },
  }
  const c = cara[s]
  return (
    <span ref={ancora} className="inline-flex shrink-0" data-gerar={s}>
      <Botao variante={c.principal ? 'primario' : 'secundario'} tam="sm" icone={c.icone} aria-expanded={aberto} aria-haspopup="dialog" onMouseDown={(e) => e.preventDefault()} onClick={() => setAberto(!aberto)}
        className={cx('num relative overflow-hidden', celular && 'h-11', c.cor)}>
        {c.rotulo}
        {s === 'gerando' && <span className="absolute inset-x-0 bottom-0 h-[3px] bg-painel3" aria-hidden><span className="block h-full bg-primario transition-[width] duration-700" style={{ width: `${pct}%` }} /></span>}
      </Botao>
      <span className="sr-only" role="status">{s === 'gerando' ? `Gerando o vídeo${pct >= 50 ? ', mais da metade' : ''}` : s === 'pronto' ? 'Vídeo pronto' : ''}</span>
      {aberto && <Balao ancora={ancora} fechar={() => setAberto(false)} rotulo="Gerar vídeo" largura={380}><PainelGerar s={s} pct={pct} fechar={() => setAberto(false)} /></Balao>}
    </span>
  )
}

function PainelGerar({ s, pct, fechar }: { s: Situacao; pct: number; fechar: () => void }) {
  const { projeto, render, id, largura } = useEditor()
  const nav = useNavigate()
  const { mandar, indo } = useMandarGerar()
  const alto = largura === 'celular' ? 'h-11' : undefined
  const prontos = `/lotes/${encodeURIComponent(id)}`, publicar = `/publicar?lote=${encodeURIComponent(id)}&item=E1`

  if (s === 'gerando' || s === 'fila') {
    const mudou = render?.rev != null && render.rev < projeto.rev
    return (
      <>
        <Titulo>{s === 'fila' ? 'Na fila para gerar' : 'Gerando o vídeo'}</Titulo>
        {s === 'gerando' ? (
          <>
            <Barra valor={render?.progresso ?? 0} className="mt-3" />
            <p className="num mt-2 text-[13px] text-texto2"><span className="font-medium text-texto">{pct}%</span>{faltam(render?.eta_s) && ` · ${faltam(render?.eta_s)!.replace('~', 'uns ')}`}</p>
          </>
        ) : <p className="mt-1.5 text-[13px] leading-5 text-texto2">{render?.mensagem || 'Começa assim que chegar a vez dele.'}</p>}
        <p className="mt-3 text-[13px] leading-5 text-texto2">{s === 'fila' ? 'Pode continuar mexendo. Deixe o app aberto e o PC na tomada.' : 'Pode continuar mexendo ou fechar esta tela: o app avisa quando terminar.'}</p>
        {mudou && <Aviso className="mt-3" titulo="Você mudou coisas depois de mandar gerar">Este vídeo sai como estava antes. Quando ele terminar, é só gerar de novo.</Aviso>}
        {s === 'fila' && <div className="mt-4 flex justify-end"><Botao className={alto} icone={Wand2} carregando={indo === 'agora'} onClick={() => void mandar(false)}>Gerar agora</Botao></div>}
      </>
    )
  }
  if (s === 'pronto') return (
    <>
      <Titulo icone={CheckCircle2}>Vídeo pronto</Titulo>
      <p className="mt-1.5 text-[13px] leading-5 text-texto2">Está em Prontos e em Publicar. Se mudar alguma coisa aqui, dá para gerar de novo.</p>
      <div className="mt-4 flex flex-wrap justify-end gap-2">
        <Botao icone={Eye} className={alto} onClick={() => nav(prontos)}>Ver o vídeo</Botao>
        <Botao variante="primario" icone={Send} className={alto} onClick={() => nav(publicar)}>Publicar</Botao>
      </div>
    </>
  )
  return (
    <>
      {s === 'erro' && <Aviso tipo="erro" className="mb-4" titulo="O vídeo não saiu">{render?.mensagem || 'Algo deu errado no meio. O projeto está inteiro: é só tentar de novo.'}</Aviso>}
      {s === 'antigo' && (
        <div className="mb-4 flex items-center gap-3 rounded-xl border border-linha bg-painel2/60 px-3.5 py-2.5">
          <p className="min-w-0 flex-1 text-[13px] leading-5 text-texto2">Já existe um vídeo pronto, de antes das últimas mudanças.</p>
          <Botao tam="sm" icone={Eye} className={alto} onClick={() => nav(prontos)}>Ver</Botao>
        </div>
      )}
      <Resumo fechar={fechar} />
      <Botoes s={s} mandar={mandar} indo={indo} />
    </>
  )
}
const Titulo = ({ children, icone: Icone }: { children: ReactNode; icone?: LucideIcon }) => <h3 className="flex items-center gap-2 text-[15px] font-semibold text-texto">{Icone && <Icone className="h-[18px] w-[18px] text-sucesso" aria-hidden />}{children}</h3>

function useMandarGerar() {
  const { id, controle } = useEditor()
  const toast = useToast()
  const oferecer = useOferecerAbrirComWindows()
  const [indo, setIndo] = useState<'agora' | 'noite' | null>(null)
  const ocupado = useRef(false)
  async function mandar(aNoite: boolean) {
    if (ocupado.current) return
    ocupado.current = true
    setIndo(aNoite ? 'noite' : 'agora')
    try {
      if (!(await tudoSalvo(controle))) { toast.erro('Suas últimas mudanças ainda não chegaram ao app. Espere um pouco e tente de novo.'); return }
      await apiDestaq.gerar(id, aNoite)
      await controle.consultar()
      if (aNoite) await oferecer()
    } catch (e) { toast.erro(e) } finally { ocupado.current = false; setIndo(null) }
  }
  return { mandar, indo }
}

function Botoes({ s, mandar, indo }: { s: Situacao; mandar: (noite: boolean) => Promise<void>; indo: 'agora' | 'noite' | null }) {
  const { edl, salvar, largura } = useEditor()
  const celular = largura === 'celular'
  const semVideo = edl.total_final <= 0, fechado = salvar === 'esperando_app'
  return (
    <>
      <div className="mt-4 flex flex-wrap justify-end gap-2">
        <Botao icone={Moon} className={cx(celular && 'h-11 flex-1')} disabled={semVideo || fechado || indo === 'agora'} carregando={indo === 'noite'} onClick={() => void mandar(true)}>Gerar à noite</Botao>
        <Botao variante="primario" icone={s === 'erro' ? RotateCcw : Wand2} className={cx(celular && 'h-11 flex-1')} disabled={semVideo || fechado || indo === 'noite'} carregando={indo === 'agora'} onClick={() => void mandar(false)}>
          {s === 'erro' ? 'Tentar de novo' : s === 'antigo' ? 'Gerar de novo' : 'Gerar agora'}
        </Botao>
      </div>
      <p className="mt-2.5 text-right text-[12px] leading-4 text-texto3">{semVideo ? 'Não sobrou vídeo para gerar: devolva algum pedaço.' : fechado ? 'O app está fechado. Abra pelo atalho Destaq para gerar.' : 'Dá para continuar mexendo enquanto gera.'}</p>
    </>
  )
}

/** Como o vídeo vai sair e o que fica de fora. */
function Resumo({ fechar }: { fechar: () => void }) {
  const { projeto, preparo, edl, setAba, largura } = useEditor()
  const { canalDe } = useCanais()
  const alto = largura === 'celular' ? 'h-11' : undefined
  const vertical = projeto.formato === 'vertical'
  const ouvindo = new Set(projeto.pedidos.filter((p) => p.estado === 'esperando').map((p) => p.n))
  const semResposta = new Set([...projeto.pedidos.filter((p) => p.estado === 'pendente').map((p) => p.n), ...projeto.pendencias.map((p) => p.n)].filter((n) => !ouvindo.has(n))).size
  const baixando = projeto.itens.filter((i) => i.ligado && i.estado === 'esperando')
  const usados = new Set(projeto.trechos.map((t) => t.video))
  const sumidos = projeto.videos.filter((v) => usados.has(v.id) && (v.sumiu || preparo[v.id]?.arquivo === 'sumiu'))
  const nomes = baixando.slice(0, 2).map((i) => `"${nomeItem(i)}"`).join(' e ') + (baixando.length > 2 ? ` e mais ${baixando.length - 2}` : '')
  const fora: { chave: string; texto: string; acao?: ReactNode }[] = [
    ...sumidos.map((v) => ({ chave: v.id, texto: `O vídeo ${v.nome} mudou de lugar.`, acao: <BotaoReligar video={v} /> })),
    ...(semResposta ? [{ chave: 'pend', texto: semResposta === 1 ? '1 pedido espera a sua resposta no chat.' : `${semResposta} pedidos esperam a sua resposta no chat.`,
      acao: <Botao tam="sm" className={alto} onClick={() => { if (largura !== 'pc') setAba('chat'); fechar() }}>Ver no chat</Botao> }] : []),
    ...(ouvindo.size ? [{ chave: 'ouv', texto: ouvindo.size === 1 ? '1 pedido espera o app terminar de ouvir o vídeo.' : `${ouvindo.size} pedidos esperam o app terminar de ouvir o vídeo.` }] : []),
    ...(baixando.length ? [{ chave: 'baix', texto: `${nomes} ${baixando.length === 1 ? 'ainda está baixando' : 'ainda estão baixando'}.` }] : []),
  ]
  // só o canal que pediu vídeos longos (para o TikTok pagar) ouve falar disso
  const curto = vertical && edl.total_final > 0 && edl.total_final < 65 && (canalDe(projeto.canal)?.lote?.longos ?? 0) > 0
  return (
    <>
      <Titulo>Gerar vídeo</Titulo>
      <dl className="mt-3 grid grid-cols-2 gap-2">
        <Dado nome="Duração"><span className="num">{duracao(edl.total_final)}</span></Dado>
        <Dado nome="Formato">{vertical ? <Smartphone className="h-4 w-4 text-texto2" aria-hidden /> : <Tv className="h-4 w-4 text-texto2" aria-hidden />}{vertical ? 'Em pé' : 'Deitado'}<span className="num text-[13px] font-normal text-texto2">{vertical ? '9:16' : '16:9'}</span></Dado>
      </dl>
      {curto && <Aviso tipo="alerta" className="mt-3" titulo="Curto para o TikTok pagar">Neste canal o vídeo precisa passar de 65 segundos, e este tem {duracao(edl.total_final)}.</Aviso>}
      {fora.length > 0 && (
        <section className="mt-4">
          <h4 className="flex items-center gap-1.5 text-[13px] font-medium text-texto"><AlertTriangle className="h-4 w-4 text-atencao" aria-hidden />O que não vai entrar</h4>
          <ul className="mt-1.5 divide-y divide-linha">
            {fora.map((x) => <li key={x.chave} className="flex min-h-10 items-center gap-3 py-1.5"><span className="min-w-0 flex-1 text-[13px] leading-[18px] text-texto2 [overflow-wrap:anywhere]">{x.texto}</span>{x.acao}</li>)}
          </ul>
        </section>
      )}
    </>
  )
}
const Dado = ({ nome, children }: { nome: string; children: ReactNode }) => (
  <div className="rounded-xl border border-linha bg-painel2/60 px-3 py-2"><dt className="text-[12px] text-texto2">{nome}</dt><dd className="mt-0.5 flex items-center gap-1.5 text-[15px] font-semibold text-texto">{children}</dd></div>
)
