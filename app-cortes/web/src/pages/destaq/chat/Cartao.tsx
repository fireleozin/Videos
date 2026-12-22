// Um cartão de resposta do app. Serve à conversa e aos pedidos à espera da aba Pedidos.
import { useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode, RefObject } from 'react'
import { createPortal } from 'react-dom'
import {
  Check, CheckCheck, ChevronDown, CircleHelp, Download, Ear, Hand, Info, Lightbulb, ListChecks, MessageCircleQuestion, PenLine, Play, Redo2, RotateCcw, SearchX, Scissors, ShieldCheck, Sparkles, Undo2, WandSparkles,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { CorpoChat } from '../../../api/destaq'
import type { OpcaoChat, RespostaChat, RespostaPedido, TipoResposta } from '../../../api/tiposDestaq'
import { Botao } from '../../../components/ui'
import { cx } from '../../../lib/formato'
import { DEIXAR } from '../../../lib/destaq/controle'
import { finalMaisPerto } from '../../../lib/destaq/edl.ts'
import { dentroDe, useEditor } from '../editor'
import { apiDestaq } from '../../../api/destaq'
import { FEITO, PROPRIOS, feitoDo, fraseDoExemplo, idDoBotao, naoOuvi, semOuvir, useAcoes } from './acoes'
import { exemplosDaFala } from './exemplos'
import { Meios } from './Meios'
import { OndeTemBipe, useBipes, useNaoEDado } from './NaoEDado'
import { Opcoes } from './Opcoes'
import { PedidoIA } from './PedidoIA'
import { ProvedorPe, useAparecer, usePe } from './pe'
import type { PeDoCartao } from './pe'
import { GRUPO_CORTES, oQueEntrou, pontoDo } from './pedidos'
import { devolverFrase } from './perguntas'
import { useSemInternet } from './internet'
import { BotoesNaoBaixou } from '../paineis/NaoBaixou'
import { fraseNaoBaixou, mmssCurto } from '../nomes'

export interface PropsCartao {
  resposta: RespostaChat
  pendencia?: string | null
  /** o que já foi respondido (id da opção, "aplicar", "nao", "todas") */
  respondida?: string | null
  /** `texto` vai junto da opção "texto" */
  responder: (opcao: string, texto?: string) => void | Promise<RespostaPedido | null>
  /** cartão sem pedido guardado no app (desfazer, gerar, IA): só marca */
  marcar: (opcao: string) => void
  frase: string
  agulha?: CorpoChat['agulha']
  selecionado?: string | null
  /** o vídeo não foi sozinho até o que entrou: mostra o momento para tocar */
  naoFoi?: boolean
  /** a pessoa já pediu outra coisa e o app já respondeu: o "não entendi" de antes não fica com botões abertos */
  velho?: boolean
  /** "Responder de novo": a pergunta que a pessoa largou volta a esperar resposta */
  reabrir?: () => void
  /** dentro da aba Pedidos: sem moldura própria */
  solto?: boolean
}

const ICONE: Partial<Record<TipoResposta, LucideIcon>> = {
  aplicado: Check, confirmar: MessageCircleQuestion, escolher: ListChecks, completar: MessageCircleQuestion, esperando: Ear, baixar: Download,
  nao_achei: SearchX, nao_sei: CircleHelp, nao_da: Hand, protegido: ShieldCheck, info: Lightbulb, controle: WandSparkles,
}
const semFoco = (e: React.MouseEvent) => e.preventDefault()

// Clique ou toque duplo: o primeiro troca o cartão, e o segundo cairia no botão que nasceu debaixo do dedo. Vale quando o
// primeiro foi num cartão que pergunta ou num par Desfazer/Refazer (data-volta), e em outro botão que o de antes; o teclado
// (detail 0) não entra na conta.
let ultimo = { x: 0, y: 0, em: -1e4, botao: null as Element | null, volta: undefined as string | undefined }
export function soUmClique(e: React.MouseEvent) {
  const botao = (e.target as Element).closest('button')
  if (!e.detail || !botao) return
  // Desfazer e Refazer podem ser o mesmo botão, já trocado ou ainda esperando o app: o segundo clique nele também não conta
  const u = ultimo, volta = botao.dataset.volta
  if ((botao !== u.botao || u.volta) && e.timeStamp - u.em < 500 && Math.hypot(e.clientX - u.x, e.clientY - u.y) < 24) { e.preventDefault(); e.stopPropagation() } else ultimo = { x: e.clientX, y: e.clientY, em: volta || e.currentTarget.querySelector('[data-decidir], [data-largar], [data-regra]') ? e.timeStamp : -1e4, botao, volta }
}

const NAO_ACHEI: RespostaChat = { tipo: 'nao_achei', resumo: 'Ouvi o vídeo todo e não achei essa fala.' }

/** Terminou de ouvir todos os vídeos? Espera um pouco, para o app ter tempo de mandar a resposta de verdade. */
export function useFalaAcabou(olhar = true): boolean {
  const { preparo } = useEditor()
  const vs = Object.values(preparo)
  const agora = olhar && vs.length > 0 && vs.every((v) => ['ok', 'sem_fala', 'erro'].includes(v.fala.estado))
  const [v, setV] = useState(false)
  useEffect(() => { if (!agora) { setV(false); return } const t = setTimeout(() => setV(true), 3000); return () => clearTimeout(t) }, [agora])
  return v
}

export function Cartao(x: PropsCartao) {
  const { projeto, preparo } = useEditor()
  const { pendencia } = x
  // de qual pedido é esta pergunta: quando ela some do projeto, foi respondida em outro lugar ou a fala chegou
  const n = useRef<number | null>(null)
  const pend = pendencia ? projeto.pendencias.find((p) => p.id === pendencia) : undefined
  // a mesma pergunta pode mudar enquanto espera (o app acabou de ouvir a fala, faltou outra coisa): vale sempre a do projeto
  const viva = useRef<RespostaChat | null>(null)
  const acabou = useFalaAcabou((pend?.resposta ?? x.resposta).tipo === 'esperando')
  // não deu para ouvir é outra coisa que "ouvi tudo e não achei"
  const surdos = semOuvir(projeto, preparo)
  const naoVeio: RespostaChat = surdos.length ? { tipo: 'nao_achei', resumo: naoOuvi(surdos.map((v) => v.nome)), guardado: pend?.resposta.guardado, botoes: [{ id: 'ouvir_de_novo', rotulo: 'Ouvir de novo' }] } : NAO_ACHEI
  if (pend) n.current = pend.n
  // já respondida: fica a pergunta que a pessoa respondeu, e não a que o app trocou no caminho
  if (pend && !x.respondida) {
    viva.current = !pend.resposta?.tipo ? null : pend.resposta.tipo === 'esperando' && acabou ? naoVeio : pend.resposta
  }
  const r = (pendencia && viva.current) || x.resposta
  const sumiu = !!pendencia && !pend && n.current !== null && !x.respondida
  const doPedido = sumiu ? projeto.pedidos.find((p) => p.n === n.current && (p.estado === 'aplicado' || p.estado === 'desfeito')) : undefined
  const voltou = r.tipo === 'aplicado' && r.botoes?.find((b) => b.agora)      // "desfaz" escrito no chat: o app já fez
  const icone = doPedido ? Check : voltou ? (voltou.id === 'refazer' ? Redo2 : Undo2) : ICONE[r.tipo] ?? Lightbulb
  const feito = !!doPedido || (r.tipo === 'aplicado' && r.pedido != null)
  // "Desfeito" com o certo verde do lado seriam dois recados contrários
  const desfeito = !voltou && feito && projeto.pedidos.find((p) => p.n === (doPedido?.n ?? r.pedido))?.estado === 'desfeito'
  const Icone = desfeito ? Undo2 : icone
  return (
    <div data-cartao onClickCapture={soUmClique} className={cx('dc-toque flex gap-2.5 text-[14px] leading-5 text-texto', !x.solto && 'rounded-card border border-linha bg-painel2/60 px-3 py-2.5')}>
      {!x.solto && <Icone className={cx('mt-0.5 h-4 w-4 shrink-0', desfeito ? 'text-texto3' : feito ? 'text-sucesso' : 'text-texto2')} aria-hidden />}
      <div className="min-w-0 flex-1">
        {doPedido
          ? <Aplicado resposta={{ tipo: 'aplicado', resumo: x.resposta.tipo === 'esperando' ? `Achei e já coloquei. ${doPedido.resumo}` : doPedido.resumo, pedido: doPedido.n, regra: r.regra }} momento solto={x.solto} />
          : <Miolo {...x} resposta={r} respondida={x.respondida ?? (sumiu ? 'outro' : null)} />}
      </div>
    </div>
  )
}

function Miolo(tudo: PropsCartao) {
  const [lugar, porLugar] = useState<HTMLElement | null>(null), [lendo, setLendo] = useState(false)
  const soltarIA = useRef<(() => void) | null>(null)
  const pe = useMemo<PeDoCartao>(() => ({ lugar, porLugar, lendo, setLendo, soltarIA }), [lugar, lendo])
  // respondeu de outro jeito, ou largou a pergunta: a IA que ainda lia este pedido para também
  const x: PropsCartao = { ...tudo, responder: (o, t) => { soltarIA.current?.(); return tudo.responder(o, t) }, marcar: (o) => { if (o === 'nao') soltarIA.current?.(); tudo.marcar(o) } }
  return <ProvedorPe value={pe}><Corpo {...x} /></ProvedorPe>
}
function Corpo(x: PropsCartao) {
  const { resposta: r, respondida, responder } = x
  const semInternet = useSemInternet()
  const nota = (t: string) => <p role="status" className="mt-1.5 text-[13px] leading-5 text-atencao">{t}</p>
  const mais = <Extras {...x} />
  switch (r.tipo) {
    case 'aplicado': return <Aplicado resposta={r} momento={x.naoFoi} solto={x.solto}>{mais}</Aplicado>
    case 'escolher': return (
      <>
        <Texto>{r.pergunta || r.resumo || 'Qual delas?'}</Texto>
        {respondida ? <Resposta resposta={r} opcao={respondida} /> : !r.opcoes?.length ? <>{x.pendencia && <Meios resposta={r} pendencia={x.pendencia} responder={responder} />}{mais}<Largar {...x} /></> : (
          <>
            {semInternet && r.opcoes.some((o) => o.midia) && nota('Sem internet. Aqui estão os que já estão neste PC.')}
            <Opcoes opcoes={r.opcoes ?? []} escolher={(o) => void responder(o)} acao="Escolher" />
            {x.naoFoi && <Botoes><IrPara para={ondeDa(r)} /></Botoes>}
            {mais}
            <Largar {...x} antes={r.todas && <Botao tam="sm" icone={CheckCheck} onMouseDown={semFoco} onClick={() => responder('todas')}>Em todas</Botao>} />
          </>
        )}
      </>
    )
    case 'confirmar': return (
      <>
        <Entendido resposta={r} confirma />
        {respondida ? <Resposta resposta={r} opcao={respondida} /> : <><VerCorte resposta={r} ir={x.naoFoi} />{mais}<Decidir {...x} /></>}
      </>
    )
    case 'completar': return <Completar {...x} />
    case 'esperando': return (
      <>
        <Texto>{r.resumo}</Texto>
        {respondida ? <><Resposta resposta={r} opcao={respondida} />{mais}</> : <>{mais}<Largar {...x} /></>}
      </>
    )
    case 'baixar': {
      const os = r.opcoes ?? []
      return (
        <>
          <Texto>{r.resumo || r.pergunta || 'Isso ainda não está neste PC.'}</Texto>
          {respondida ? <Resposta resposta={r} opcao={respondida} /> : (
            <>
              {os.length > 1 && <Opcoes opcoes={os} escolher={(o) => void responder(o)} acao="Baixar e pôr" />}
              {semInternet && nota('Sem internet agora. Baixe quando ela voltar, ou escolha um que já está neste PC em Colocar.')}
              {os.length === 1 && os[0].rotulo && <p className="mt-1.5 text-[13px] text-texto2">Vai baixar: {os[0].rotulo}</p>}
              {mais}
              <Largar {...x} antes={os.length <= 1 && <Botao tam="sm" icone={Download} onMouseDown={semFoco} onClick={() => responder(os[0]?.id ?? 'aplicar')}>Baixar e pôr</Botao>} />
            </>
          )}
        </>
      )
    }
    case 'nao_achei': case 'nao_sei': return <SemBeco {...x} />
  }
  return <><Entendido resposta={r} />{mais}</>
}

/** Tudo o que o app entendeu, antes de qualquer botão: uma linha por mudança, os avisos e a pergunta. Nada fica escondido. */
function Entendido({ resposta: r, confirma }: { resposta: RespostaChat; confirma?: boolean }) {
  const { largura } = useEditor()
  const linhas = (r.linhas ?? []).filter(Boolean), avisos = (r.avisos ?? []).filter(Boolean)
  // uma linha só, igual ao resumo: não repete
  const lista = linhas.length === 1 && linhas[0].replace(/\.$/, '') === r.resumo.replace(/\.$/, '') ? [] : linhas
  // toda proposta termina perguntando, e diz que é o que o app entendeu
  const pergunta = r.pergunta && r.pergunta !== r.resumo ? r.pergunta : confirma && !/\?\s*$/.test(r.resumo) ? 'Faço assim?' : ''
  const resumo = confirma && r.resumo && !/^entendi/i.test(r.resumo) && !/\?\s*$/.test(r.resumo) ? `Entendi: ${/^\p{Lu}\p{Ll}/u.test(r.resumo) ? r.resumo.charAt(0).toLowerCase() + r.resumo.slice(1) : r.resumo}` : r.resumo
  const ressalvas = avisos.map((a, k) => <p key={k} data-coisa className="mt-1.5 flex items-start gap-1.5 text-[13px] leading-5 text-atencao"><Info className="mt-[3px] h-3.5 w-3.5 shrink-0" aria-hidden /><span className="min-w-0 break-words">{a}</span></p>)
  // onde a lista pode não caber, o que ficou de fora do pedido vem antes dela
  const antes = confirma && largura !== 'pc'
  return (
    <>
      {resumo && <Texto>{resumo}</Texto>}
      {antes && ressalvas}
      {lista.length > 0 && <ul aria-label="O que vai mudar" className="mt-1.5 list-disc space-y-1 pl-[18px] marker:text-texto3">{lista.map((l, k) => <li key={k} data-coisa className="break-words">{l}</li>)}</ul>}
      {!antes && ressalvas}
      {pergunta && <p className={cx('break-words', r.resumo && 'mt-1.5')}>{pergunta}</p>}
    </>
  )
}

/** O pé do cartão: gruda embaixo quando o cartão é mais alto que a conversa, e por isso está sempre à vista. */
const classePe = (solto: boolean | undefined) => cx('sticky bottom-0 z-[1] border-t border-linha', solto ? '-mx-3 -mb-2.5 rounded-b-card bg-painel px-3' : '-mb-2.5 -ml-[38px] -mr-3 rounded-b-card bg-painel2 px-2')
/** "Deixa pra lá" existe em toda pergunta aberta. Sem pergunta guardada no app, só fecha o cartão. */
const deixar = (x: PropsCartao) => { if (x.pendencia) void x.responder(DEIXAR); else x.marcar('nao') }
function Largar({ antes, depois, ...x }: PropsCartao & { antes?: ReactNode; depois?: ReactNode }) {
  const { largura } = useEditor()
  const pe = usePe(), ref = useRef<HTMLDivElement>(null), [escondidas, descer] = useEscondidas(ref)
  // a IA está lendo: quem para tudo é o Cancelar dela, e dois botões quase iguais confundem
  if (pe?.lendo) return null
  // fora do PC, numa linha só: cada linha do pé é uma linha a menos de conversa. Com três botões, o "Mais" não cabe nela
  const barra = largura !== 'pc', aperta = barra && !!depois, faixa = !barra || aperta
  return (
    <div ref={ref} data-largar style={espacoMais(faixa ? escondidas : 0, 8, 6)} className={cx(classePe(x.solto), 'flex gap-1.5 pb-1.5', !aperta && 'flex-wrap')}>
      {faixa && <Mais n={escondidas} descer={descer} faixa />}
      <span ref={pe?.porLugar} className="contents" />
      {antes}
      <Botao tam="sm" variante={antes ? 'fantasma' : 'secundario'} className={aperta ? '!px-2.5' : undefined} onMouseDown={semFoco} onClick={() => deixar(x)}>Deixa pra lá</Botao>
      {depois && <span className={aperta ? 'min-w-0 [&_svg]:hidden [&>button]:!whitespace-normal [&>button]:!px-2 [&>button]:!text-[12px] [&>button]:!leading-4' : 'contents'}>{depois}</span>}
      {!faixa && <Mais n={escondidas} descer={descer} />}
    </div>
  )
}

/** O que está atrás do pé, dito nele mesmo, sem tapar texto: na linha dos botões ou numa faixa em cima deles. A margem negativa
 *  devolve a altura da faixa: o cartão não muda de tamanho quando ela aparece, e a conversa não pula. */
const FAIXA = 20
const espacoMais = (n: number, margem: number, respiro: number) => ({ marginTop: margem - (n ? FAIXA : 0), paddingTop: respiro + (n ? FAIXA : 0) })
function Mais({ n, descer, faixa }: { n: number; descer: () => void; faixa?: boolean }) {
  if (!n) return null
  return (
    <button type="button" data-mais={faixa ? 'faixa' : ''} aria-label={`Ver mais ${n}`} title="Ver o resto" onMouseDown={semFoco} onClick={descer}
      className={cx('flex justify-center whitespace-nowrap text-[12px] font-medium text-texto', faixa ? 'absolute inset-x-0 -top-5 h-11 items-start [@media(pointer:fine)]:top-0 [@media(pointer:fine)]:h-5'
        : 'ml-auto min-w-[44px] shrink-0 flex-col items-center rounded-[10px] border border-atencao/50 bg-painel3 leading-4')}>
      {faixa ? <span className="mt-5 inline-flex h-5 items-center gap-1 [@media(pointer:fine)]:mt-0"><ChevronDown className="h-4 w-4 text-atencao" aria-hidden />Mais {n}</span>
        : <><ChevronDown className="h-4 w-4 text-atencao" aria-hidden />Mais {n}</>}</button>
  )
}

/** "Faço assim?": os botões que fecham o cartão. Ficam sempre à vista, no pé do cartão, mesmo que a proposta seja mais
 *  alta que a conversa; fora do PC são largos. "Não era isso" traz outras leituras neste mesmo cartão; se o app não tiver o que
 *  perguntar, a frase volta ao campo, para a pessoa corrigir. */
function Decidir(x: PropsCartao) {
  const { largura, escreverNoChat } = useEditor()
  const { resposta: r, responder } = x
  // na tela mais estreita, o "Mais" na linha dos botões deixaria os dois de decidir pequenos: vai na faixa
  const barra = largura !== 'pc', estreito = barra && window.innerWidth < 400, faixa = !barra || estreito
  // "desfaz os 5": quem faz é o app, com o "aplicar"; o botão diz o que vai acontecer
  const desfaz = !r.ops?.length ? r.botoes?.find((b) => b.id === 'desfazer') : undefined
  const naoEra = async () => {
    const veio = await responder('nao')
    // o app achou outra leitura da frase e pergunta neste cartão (ou não conseguiu responder): ela não volta ao campo
    if (veio === null || veio?.pendencia) return
    const frase = x.frase || r.guardado?.frase
    if (!frase) return
    escreverNoChat('')
    devolverFrase({ frase, agulha: x.agulha ?? r.guardado?.agulha ?? null })
  }
  const alto = barra ? '!h-12 flex-1 !px-2 !text-[15px]' : '!h-9 !px-2 !text-[13px]'
  const pe = useRef<HTMLDivElement>(null), [escondidas, descer] = useEscondidas(pe)
  return (
    <div ref={pe} data-decidir style={espacoMais(faixa ? escondidas : 0, 10, estreito ? 4 : 8)} className={cx(classePe(x.solto), estreito ? 'pb-1' : 'pb-2')}>
      {faixa && <Mais n={escondidas} descer={descer} faixa />}
      <div className={barra ? 'flex gap-1' : 'flex gap-1 [&>button]:flex-1'}>
        <Botao variante="primario" icone={desfaz ? Undo2 : Check} className={alto} onMouseDown={semFoco} onClick={() => responder('aplicar')}>{desfaz ? desfaz.rotulo || 'Desfazer' : 'Aplicar'}</Botao>
        <Botao className={alto} onMouseDown={semFoco} onClick={() => void naoEra()}>Não era isso</Botao>
        {/* no celular, em duas linhas: os dois de decidir continuam largos */}
        <Botao variante="fantasma" className={barra ? '!h-12 w-12 !whitespace-normal !px-1 !text-[12px] !leading-4' : alto} onMouseDown={semFoco} onClick={() => deixar(x)}>Deixa pra lá</Botao>
        {!faixa && <Mais n={escondidas} descer={descer} />}
      </div>
    </div>
  )
}

/** Quantas linhas da proposta (ou opções) estão atrás do pé, que gruda embaixo quando o cartão não cabe, e como chegar nelas. */
function useEscondidas(pe: RefObject<HTMLDivElement>): [number, () => void] {
  const [n, setN] = useState(0)
  useEffect(() => {
    const b = pe.current, cartao = b?.parentElement, rola = b?.closest<HTMLElement>('[data-rolagem]')
    if (!b || !cartao || !rola) return
    const olhar = () => {
      const topo = b.getBoundingClientRect().top, fim = [...cartao.children].filter((x) => x !== b).pop()?.getBoundingClientRect().bottom ?? 0
      // encostado no fim do cartão: não há nada atrás dele (com a faixa do "Mais", ele sobe a altura dela)
      setN(fim <= topo + 1 + (b.querySelector('[data-mais="faixa"]') ? FAIXA : 0) ? 0 : [...cartao.querySelectorAll('[data-coisa]')].filter((x) => x.getBoundingClientRect().bottom > topo + 3).length)
    }
    olhar()
    rola.addEventListener('scroll', olhar, { passive: true })
    const o = new ResizeObserver(olhar)
    o.observe(cartao); o.observe(rola); o.observe(b, { box: 'border-box' })
    return () => { rola.removeEventListener('scroll', olhar); o.disconnect() }
  }, [pe])
  return [n, () => {
    const b = pe.current, rola = b?.closest<HTMLElement>('[data-rolagem]')
    if (b && rola) rola.scrollBy({ top: Math.max(60, b.getBoundingClientRect().top - rola.getBoundingClientRect().top - 24), behavior: 'smooth' })
  }]
}
const Texto = ({ children }: { children: React.ReactNode }) => <p className="whitespace-pre-line break-words">{children}</p>
/** `contar`: entram na conta do "Mais" quando ficam atrás do pé */
const Botoes = ({ children, contar }: { children: React.ReactNode; contar?: boolean }) => <div data-coisa={contar || undefined} className="mt-2 flex flex-wrap gap-1.5">{children}</div>

/** O que a pessoa escolheu, no lugar dos botões. */
function Resposta({ resposta: r, opcao }: { resposta: RespostaChat; opcao: string }) {
  const { edl } = useEditor()
  const o = r.opcoes?.find((y) => y.id === opcao)
  const nome = (y: OpcaoChat) => y.rotulo || (y.achado ? `${y.video !== undefined && y.inicio !== undefined ? `${mmssCurto(finalMaisPerto(edl, y.video, y.inicio))}, ` : ''}"${[y.antes, y.achado, y.depois].filter(Boolean).join(' ')}"` : 'esta')
  const noPonto = (q: string) => { const [, v, s] = q.split(':'); return `Em ${mmssCurto(finalMaisPerto(edl, v, Number(s)))}` }
  const t = opcao === 'nao' ? 'Deixei de lado' : opcao === 'outro' ? 'Já respondido' : opcao.startsWith('aqui:') ? noPonto(opcao) : opcao === 'marcado' ? 'Marquei no vídeo' : opcao === 'ia' ? 'A IA leu' : opcao === 'todas' ? 'Em todas' : opcao === 'aplicar' ? 'Pode aplicar' : opcao === 'texto' ? 'Respondido' : o ? nome(o) : 'Respondido'
  return <p className="mt-1.5 flex items-start gap-1.5 text-[13px] leading-5 text-texto2">{opcao !== 'nao' && <Check className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />}<span className="line-clamp-2 min-w-0">{t}</span></p>
}

const GUARDEI = 'Guardei: vale em todo vídeo novo do Destaq Cut.'
/** os cortes automáticos não sabem fazer estas: não adianta perguntar */
const SO_NO_DESTAQ = new Set(['legenda.ligada', 'legenda.caixa_alta', 'legenda.fundo'])
function Aplicado({ resposta: r, momento, solto, children }: { resposta: RespostaChat; momento?: boolean; solto?: boolean; children?: ReactNode }) {
  const { projeto, edl, controle, irPara, setAba, mandar } = useEditor()
  // "Desfiz: …": o cartão é do que foi desfeito, e o Refazer vem nos botões
  const p = r.pedido != null && !r.botoes?.some((b) => b.agora) ? projeto.pedidos.find((y) => y.n === r.pedido) : undefined
  const desfeito = p?.estado === 'desfeito'
  const ponto = p ? pontoDo(p, projeto, edl) : null
  const onde = ponto && !ponto.fora ? ponto : r.ir_para
  const entrou = useMemo(() => (p && !desfeito && p.por !== 'sugestao' ? oQueEntrou(p, projeto, edl, r.resumo, r.ops) : []), [p, desfeito, projeto, edl, r])
  // o que vai no vídeo todo não tem um momento
  const aqui = momento && !desfeito && (ponto ? !ponto.fora : !p && !!r.ir_para) ? onde : undefined
  const entra = aqui && projeto.itens.find((i) => p?.alvos.includes(i.id) && i.video === aqui.video && Math.abs(i.inicio - aqui.s) < 0.05)
  const ir = aqui && <IrPara para={aqui} antes={entra ? -dentroDe([entra.inicio, entra.fim]) : 0} />
  const falhou = p && !desfeito ? projeto.itens.find((i) => p.alvos.includes(i.id) && i.estado === 'erro') : undefined
  // `regra` só vem quando a pessoa disse "sempre"
  const sempre = !desfeito && r.regra ? projeto.regras.find((y) => y.chave === r.regra!.chave) : undefined
  const regra = !desfeito && r.regra?.pergunta_cortes && !SO_NO_DESTAQ.has(r.regra.chave) ? projeto.regras.find((y) => y.chave === r.regra!.chave) : undefined
  const [respondeu, setRespondeu] = useState(false)
  const pergunta = !!regra && regra.nos_cortes == null && !respondeu
  const responderRegra = (nos_cortes: boolean) => {
    if (!regra || respondeu) return
    setRespondeu(true)
    mandar([{ op: 'regra.definir', chave: regra.chave, valor: regra.valor, nos_cortes }], { grupo: `${GRUPO_CORTES}${regra.chave}` })
  }
  return (
    <>
      {!(falhou && /^Baixando/.test(r.resumo)) && <p className={cx('whitespace-pre-line break-words', desfeito && 'text-texto2 line-through')}>{r.resumo.replace(/^Entendi assim:/, 'Feito:')}</p>}
      {entrou.length > 0 && <ul aria-label="O que entrou" className="mt-1 text-[13px] leading-5 text-texto2">{entrou.map((e) => <li key={e} className="break-words">{e}</li>)}</ul>}
      {p?.por === 'sugestao'
        ? <Botoes><Botao tam="sm" icone={ListChecks} onMouseDown={semFoco} onClick={() => setAba('pedidos')}>Ver a lista</Botao></Botoes>
        : p && (
          <Botoes contar>
            {desfeito
              ? <><span className="self-center text-[13px] text-texto2">Desfeito</span><Botao tam="sm" variante="fantasma" icone={Redo2} data-volta="refazer" onMouseDown={semFoco} onClick={() => controle.refazer(p.n)}>Refazer</Botao></>
              : <>
                {ir}
                {onde && <Botao tam="sm" icone={Play} onMouseDown={semFoco} onClick={() => irPara(onde.video, onde.s, { antes: 2, tocar: true })}>Ver</Botao>}
                <Botao tam="sm" variante="fantasma" icone={Undo2} data-volta="desfazer" onMouseDown={semFoco} onClick={() => controle.desfazer(p.n)}>Desfazer</Botao>
              </>}
          </Botoes>
        )}
      {!p && ir && <Botoes>{ir}</Botoes>}
      {falhou && <div role="status" className="mt-1.5"><p className="text-[13px] leading-5 text-atencao">{fraseNaoBaixou(falhou.nome ?? 'o arquivo')}</p><Botoes><BotoesNaoBaixou item={falhou} /></Botoes></div>}
      {sempre && !regra && <p className="mt-1.5 text-[13px] leading-5 text-texto2">{GUARDEI}</p>}
      {regra && !pergunta && <p className="mt-1.5 text-[13px] text-texto2">{regra.nos_cortes ? 'Vale também nos cortes automáticos.' : 'Vale só no Destaq Cut, em todo vídeo novo.'}</p>}
      {children}
      {pergunta && <PeDosCortes solto={solto} responder={responderRegra} />}
    </>
  )
}
/** A pergunta que o "sempre" deixa: muda os próximos cortes do canal, então fica no pé do cartão, sempre à vista. */
function PeDosCortes({ solto, responder }: { solto?: boolean; responder: (nosCortes: boolean) => void }) {
  const pe = useRef<HTMLDivElement>(null), [escondidas, descer] = useEscondidas(pe)
  return (
    <>
      <p data-coisa className="mt-1.5 text-[13px] leading-5 text-texto2">{GUARDEI}</p>
      <div ref={pe} data-regra role="group" aria-label="Valer também nos cortes automáticos" style={espacoMais(escondidas, 8, 6)} className={cx(classePe(solto), 'pb-1.5')}>
        <Mais n={escondidas} descer={descer} faixa />
        <p className="text-[13px] leading-[18px]">Quer que valha também nos cortes automáticos?<span className="block text-texto2">Muda a legenda dos próximos cortes do canal.</span></p>
        <div className="mt-1.5 flex gap-1.5">
          <Botao tam="sm" onMouseDown={semFoco} onClick={() => responder(true)}>Sim</Botao>
          <Botao tam="sm" variante="fantasma" onMouseDown={semFoco} onClick={() => responder(false)}>Só no Destaq Cut</Botao>
        </div>
      </div>
    </>
  )
}

const ondeDa = (r: RespostaChat) => r.ir_para ?? (r.opcoes?.length === 1 && r.opcoes[0].video !== undefined && r.opcoes[0].inicio !== undefined ? { video: r.opcoes[0].video, s: r.opcoes[0].inicio } : null)
/** O momento de que o cartão fala, para tocar quando o vídeo não foi sozinho até lá. */
function IrPara({ para, antes = 0 }: { para?: { video: string; s: number } | null; antes?: number }) {
  const { edl, irPara, largura } = useEditor()
  if (!para) return null
  const t = mmssCurto(finalMaisPerto(edl, para.video, para.s))
  return <button type="button" onMouseDown={semFoco} onClick={() => irPara(para.video, para.s, { antes })} title="Ir para este ponto do vídeo" aria-label={`Ir para ${t}`}
    className={cx('num self-center rounded px-1 text-[13px] font-medium text-texto underline decoration-linha2 underline-offset-[3px] hover:decoration-texto', largura === 'celular' ? 'h-11 min-w-[44px]' : 'h-8')}>{t}</button>
}

/** Corte grande: dá para ver o pedaço antes de aceitar. */
function VerCorte({ resposta: r, ir }: { resposta: RespostaChat; ir?: boolean }) {
  const { irPara } = useEditor()
  const op = r.ops?.find((o) => typeof o.video === 'string' && typeof o.inicio === 'number')
  const momento = ir && r.ir_para ? <IrPara para={r.ir_para} /> : null
  if (!op) return momento && <Botoes>{momento}</Botoes>
  const corte = op.op === 'trecho.cortar'
  return <Botoes>{momento}<Botao tam="sm" icone={corte ? Scissors : Play} onMouseDown={semFoco} onClick={() => irPara(String(op.video), Number(op.inicio), { tocar: true, antes: corte ? 1 : 2 })}>{corte ? 'Ver o pedaço' : 'Ver o ponto'}</Botao></Botoes>
}

/** "Não entendi" e "não achei" nunca são beco sem saída: até 3 caminhos prontos, os botões do app e, por último, escrever de
 *  outro jeito. Num "não achei" que ainda dá para pôr, quem faz é o app (o pedido é o mesmo); senão, as mudanças vão daqui. */
function SemBeco(x: PropsCartao) {
  const { projeto, controle, mandar, mostrarOQueEntrou, escreverNoChat, pendentes } = useEditor()
  const { resposta: r, respondida, responder, pendencia } = x
  const caminhos = (r.opcoes ?? []).filter((o) => pendencia || o.ops?.length).slice(0, 3)
  const pe = usePe()
  // escolheu aqui: o cartão mostra o que entrou, com Desfazer. Se o app não aceitou, os caminhos voltam
  const [pedindo, setPedindo] = useState(false)
  const [feito, setFeito] = useState<{ id: string; depoisDe: number; naoFoi: boolean } | null>(null)
  const dela = feito ? projeto.pedidos.find((p) => p.n > feito.depoisDe && p.por === 'chat') : undefined
  const indo = !!feito && !dela && pendentes > 0
  const escolher = (id: string) => {
    if (pendencia) { void responder(id); return }
    if (indo || dela) return
    pe?.soltarIA.current?.()
    const o = caminhos.find((y) => y.id === id)!, antes = controle.ler().projeto, depoisDe = Math.max(0, ...projeto.pedidos.map((p) => p.n))
    mandar(o.ops!, { por: 'chat' })
    if (controle.ler().projeto === antes) return      // não coube, e o app já disse por quê
    const op = o.ops!.find((y) => typeof y.video === 'string' && typeof y.inicio === 'number')
    setFeito({ id, depoisDe, naoFoi: !!op && !mostrarOQueEntrou({ video: String(op.video), s: Number(op.inicio) }) })
  }
  const deOutroJeito = async () => {
    // a pergunta acaba aqui: a frase nova é um pedido novo, e não o resto deste
    if (pendencia && await responder('nao') === null) return
    escreverNoChat('')
    const frase = x.frase || r.guardado?.frase
    if (frase) devolverFrase({ frase, agulha: x.agulha ?? r.guardado?.agulha ?? null, deNovo: !pendencia })
  }
  // já veio outro pedido: a pergunta "Quer que a IA leia?" não fica no ar sem botão que responda
  const superado = !!x.velho && !pendencia && !respondida && !pedindo && r.tipo === 'nao_sei' && /\?\s*$/.test(r.pergunta || r.resumo)
  if (respondida && (pendencia || respondida === 'nao')) return <><Entendido resposta={r} /><Resposta resposta={r} opcao={respondida} /></>
  if (feito && dela) return <><Texto>{r.resumo}</Texto><Resposta resposta={r} opcao={feito.id} /><div className="mt-2"><Aplicado resposta={{ tipo: 'aplicado', resumo: dela.resumo, pedido: dela.n, ops: caminhos.find((o) => o.id === feito.id)?.ops }} momento={feito.naoFoi} /></div></>
  return (
    <>
      <Entendido resposta={superado ? { ...r, resumo: 'Não entendi este pedido.', pergunta: undefined } : r} />
      {indo ? <Resposta resposta={r} opcao={feito.id} /> : <>
        {caminhos.length > 0 && !respondida && (pendencia || !x.velho) && <Opcoes opcoes={caminhos} escolher={escolher} acao="Fazer" />}
        {pendencia && r.tipo === 'nao_achei' && <Meios resposta={r} pendencia={pendencia} responder={responder} />}
        <Extras {...x} exemplosAte={caminhos.length ? 1 : undefined} aoPedirIA={setPedindo} />
        {!respondida && (pendencia || !x.velho) && <Largar {...x} depois={!pedindo && <Botao tam="sm" variante="fantasma" icone={PenLine} onMouseDown={semFoco} onClick={() => void deOutroJeito()}>Escrever de outro jeito</Botao>} />}
      </>}
    </>
  )
}

/** Falta um pedaço do pedido: os meios de responder vêm sempre, mande o app botão ou não. */
function Completar(x: PropsCartao) {
  const { resposta: r, respondida, responder, pendencia } = x
  return (
    <>
      <Entendido resposta={r} />
      {respondida ? <Resposta resposta={r} opcao={respondida} /> : <>
        {pendencia && <Meios resposta={r} pendencia={pendencia} responder={responder} />}
        <Extras {...x} />
        <Largar {...x} />
      </>}
    </>
  )
}

/** Os botões que o app mandou junto com a resposta, na ordem dele. O que a tela não sabe fazer agora não aparece. */
export function Extras(x: PropsCartao & { exemplosAte?: number; /** o cartão do custo abriu ou fechou */ aoPedirIA?: (aberto: boolean) => void }) {
  const { ia, escreverNoChat, relogio, largura, projeto, fala, id, controle, salvar } = useEditor()
  const { resposta: r, pendencia, respondida, responder, marcar } = x
  const acaoDe = useAcoes({ responderAqui: pendencia ? (o) => void responder(o) : undefined, pedido: r.pedido, reabrir: x.reabrir, frase: x.frase || r.guardado?.frase })
  const [pedindo, setPedindoIA] = useState(false)
  const [cancelou, setCancelou] = useState(false)
  const setPedindo = (v: boolean, desistiu = false) => { setPedindoIA(v); setCancelou(desistiu); x.aoPedirIA?.(v) }
  const [explicou, setExplicou] = useState(false)
  // riscar a palavra e tocar nela são o mesmo lugar: um botão só
  const daPalavra = (r.botoes ?? []).filter((b) => b.id === 'riscar' || b.id === 'palavra'), abreFala = daPalavra.length > 1 ? { ...daPalavra[0], rotulo: 'Abrir a fala' } : null
  const botoes = (r.botoes ?? []).flatMap((b) => (!abreFala || !daPalavra.includes(b) ? [b] : b === daPalavra[0] ? [abreFala] : [])).filter((b, k, l) => l.findIndex((y) => y.id === b.id && y.rotulo === b.rotulo) === k)
  // mudança feita por um botão daqui: o cartão mostra o que entrou, com Desfazer
  const [posto, setPosto] = useState<{ depoisDe: number; resumo: string } | null>(null)
  const por = (resumo: string) => setPosto({ depoisDe: Math.max(0, ...projeto.pedidos.map((p) => p.n)), resumo })
  const dela = posto ? projeto.pedidos.find((p) => p.n > posto.depoisDe) : undefined
  const naoEDado = useNaoEDado(por), bipes = useBipes()
  const [pedindoFala, setPedindoFala] = useState(false)
  const [verExemplos, setVerExemplos] = useState(false)
  // "borrar" respondendo a uma pergunta: marcou a área, a pergunta acabou
  const [borroes, setBorroes] = useState<number | null>(null)
  const marcou = borroes !== null && projeto.desfoques.length > borroes
  useEffect(() => {
    if (!marcou || !pendencia) return
    setBorroes(null)
    marcar('marcado')
    void apiDestaq.responder(id, pendencia, 'nao').then(() => controle.consultar()).catch(() => {})
  }, [marcou]) // eslint-disable-line react-hooks/exhaustive-deps
  const tem = (id: string) => botoes.find((b) => idDoBotao(b) === id)
  // o que o cartão já traz pronto não aparece duas vezes
  const jaTem = !pendencia ? (r.tipo === 'confirmar' ? ['desfazer'] : []) : r.tipo === 'confirmar' || r.tipo === 'baixar' ? ['aplicar', 'nao', 'desfazer'] : r.tipo === 'completar' || r.tipo === 'nao_achei' ? ['aqui', 'nao'] : ['nao']
  const comuns = botoes.filter((b) => !PROPRIOS.includes(idDoBotao(b)) && !jaTem.includes(b.id)).flatMap((b) => { const a = acaoDe(b); return a ? [{ b, a }] : [] })
  const mandados = botoes.filter((b) => idDoBotao(b) === 'exemplo').map(fraseDoExemplo).filter(Boolean), maisExemplos = tem('exemplos')
  const exemplos = [...new Set([...mandados.slice(0, x.exemplosAte), ...(verExemplos ? exemplosDaFala(fala) : [])])]
  const pedeIa = ia.pode ? tem('ia') : undefined, placa = tem('nao_e_placa'), dado = bipes.length || naoEDado.procurando ? tem('nao_e_dado') : undefined
  // o app respondeu sobre dado pessoal, mas nada neste vídeo saiu com bipe por isso
  const semBipe = !!tem('nao_e_dado') && !dado && !!fala && projeto.videos.every((v) => fala[v.id]?.protegidas && fala[v.id].estado !== 'ouvindo')
  const [marca = '', quais = ''] = respondida && !pendencia ? respondida.split(':') : []
  const bFeito = botoes.find((b) => b.id === marca), feito = bFeito ? feitoDo(bFeito, quais, projeto, salvar) : FEITO[marca]
  // "Quer que a IA leia?": o botão que responde fica no pé, sempre à vista
  const pe = usePe(), noPe = pe?.lugar
  const botaoIa = pedeIa && !pedindo && !feito && <Botao tam="sm" icone={Sparkles} onMouseDown={semFoco} onClick={() => setPedindo(true)}>{pedeIa.rotulo || 'Pedir à IA'}</Botao>
  const soltos = comuns.length > 0 || (placa && !explicou) || dado || (botaoIa && !noPe) || (maisExemplos && !verExemplos)
  const embaixo = exemplos.length > 0 && !pedindo && !respondida
  // superado: só continua o que a pessoa já tinha começado neste cartão; o resto vira um jeito de trazer a frase de volta
  const frase = x.frase || r.guardado?.frase
  if (x.velho && !pendencia && (r.tipo === 'nao_sei' || r.tipo === 'nao_achei') && !pedindo && !pedindoFala && !posto && !feito) return !respondida && frase ? <Botoes><Botao tam="sm" variante="fantasma" icone={RotateCcw} onMouseDown={semFoco} onClick={() => { escreverNoChat(''); devolverFrase({ frase, agulha: x.agulha ?? r.guardado?.agulha ?? null, deNovo: true }) }}>Tentar de novo</Botao></Botoes> : null
  if (posto && dela) return <div className="mt-2"><Aplicado resposta={{ tipo: 'aplicado', resumo: posto.resumo, pedido: dela.n }} /></div>
  return (
    <>
      {feito ? <p role="status" className="mt-1.5 text-[13px] text-texto2">{feito}</p> : soltos && (
        <Botoes>
          {comuns.map(({ b, a }, k) => <Botao key={`${b.id}${k}`} data-coisa tam="sm" icone={a.icone} disabled={a.pode === false} onMouseDown={semFoco} onClick={() => {
            if (b.id === 'ouvir_de_novo') setPedindoFala(true)
            if (b.id === 'voz_alta') por(FEITO.voz_alta)
            if (b.id === 'borrar' && pendencia) setBorroes(projeto.desfoques.length)
            const quais = a.fazer()
            if (FEITO[b.id] && !a.repete && !pendencia) marcar(quais ? `${b.id}:${quais}` : b.id)
          }}>{b.rotulo || a.rotulo}</Botao>)}
          {placa && !explicou && <Botao tam="sm" onMouseDown={semFoco} onClick={() => { relogio.pausar(); setExplicou(true); window.dispatchEvent(new Event('destaq:apontar-placa')) }}>{placa.rotulo || 'Não é placa'}</Botao>}
          {dado && <Botao tam="sm" onMouseDown={semFoco} onClick={() => void naoEDado.pedir()}>{dado.rotulo || 'Não é dado pessoal'}</Botao>}
          {!noPe && botaoIa}
          {maisExemplos && !verExemplos && <Botao tam="sm" icone={Lightbulb} onMouseDown={semFoco} onClick={() => setVerExemplos(true)}>{maisExemplos.rotulo || 'Ver exemplos'}</Botao>}
        </Botoes>
      )}
      {noPe && botaoIa && createPortal(botaoIa, noPe)}
      {explicou && <p role="status" className="mt-1.5 text-texto2">Vá até o momento em que o borrão aparece no vídeo, {largura === 'celular' ? 'toque' : 'clique'} nele e confirme "Não é placa".</p>}
      {dado && naoEDado.procurando && bipes.length > 0 && <OndeTemBipe />}
      {semBipe && <p className="mt-1.5 text-texto2">Neste vídeo, nenhuma fala saiu com bipe por isso.</p>}
      {pedindoFala && !respondida && <OuviuDeNovo {...x} />}
      {pedeIa && pedindo && <PedidoIA frase={x.frase || r.guardado?.frase || ''} agulha={x.agulha ?? r.guardado?.agulha ?? null} selecionado={x.selecionado ?? r.guardado?.selecionado ?? null} velho={x.velho} fechar={(desistiu) => setPedindo(false, desistiu)} acabou={() => {
        if (!pendencia) { marcar('ia'); return }
        if (r.tipo !== 'nao_sei') return
        // a resposta da IA toma o lugar desta pergunta
        marcar('ia')
        void apiDestaq.responder(id, pendencia, 'nao').then(() => controle.consultar()).catch(() => {})
      }} />}
      {cancelou && !respondida && <Cancelado />}
      {embaixo && (
        <div className="mt-2.5"><p className="mb-1 text-[13px] text-texto2">{pedeIa ? 'Ou tente assim:' : 'Tente assim:'}</p>
          <div className="flex flex-col items-start gap-1">{exemplos.map((f) => <Exemplo key={f} frase={f} usar={() => escreverNoChat(f)} />)}</div></div>
      )}
    </>
  )
}

function Cancelado() {
  const ref = useRef<HTMLParagraphElement>(null)
  useAparecer(ref)
  return <p ref={ref} role="status" className="mt-1.5 text-[13px] leading-5 text-texto2">Cancelado. Nada mudou no vídeo.</p>
}

/** Depois de "Ouvir de novo": como vai, e procurar outra vez quando a fala chegar. O pedido é o mesmo, com o ponto de antes. */
function OuviuDeNovo(x: PropsCartao) {
  const { preparo, projeto, id, controle } = useEditor()
  const { resposta: r, pendencia } = x
  const comecou = useRef(false)
  const falas = projeto.videos.map((v) => preparo[v.id]?.fala), ouvindo = falas.filter((f) => f?.estado === 'fazendo' || f?.estado === 'fila')
  if (ouvindo.length) comecou.current = true
  const frase = x.frase || r.guardado?.frase || ''
  if (semOuvir(projeto, preparo).length) return comecou.current ? <p role="status" className="mt-1.5 text-texto2">Tentei de novo e ainda não consegui ouvir. Dá para editar parando no ponto.</p> : <p role="status" className="mt-1.5 text-texto2">Vou ouvir de novo…</p>
  if (ouvindo.length) return <p role="status" className="mt-1.5 text-texto2">Ouvindo de novo…</p>
  const procurar = async () => {
    if (pendencia) { x.marcar('texto'); await apiDestaq.responder(id, pendencia, 'nao').catch(() => {}) }
    void controle.pedir(frase, x.agulha ?? r.guardado?.agulha ?? null, x.selecionado ?? r.guardado?.selecionado ?? null)
  }
  return <div role="status" className="mt-1.5"><p>Agora ouvi.</p>{frase && <Botoes><Botao tam="sm" icone={Ear} onMouseDown={semFoco} onClick={() => void procurar()}>Procurar a fala de novo</Botao></Botoes>}</div>
}

/** Frase pronta: põe no campo, para a pessoa ver e mandar. */
export function Exemplo({ frase, usar, largo }: { frase: string; usar: () => void; largo?: boolean }) {
  return (
    <button type="button" data-coisa onMouseDown={semFoco} onClick={usar} title="Põe no campo para você conferir e mandar"
      className={cx('min-h-[32px] max-w-full rounded-[10px] border border-linha bg-painel px-2.5 py-1 text-left text-[14px] leading-5 text-texto transition-colors hover:border-linha2 hover:bg-painel3', largo && 'min-h-[40px] w-full px-3 py-2')}>
      <span className="break-words">"{frase}"</span>
    </button>
  )
}
