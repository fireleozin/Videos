// Um cartão de resposta do app. Serve à conversa e aos pedidos à espera da aba Pedidos.
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Check, CheckCheck, CircleHelp, Download, Ear, Hand, Info, Lightbulb, ListChecks, MessageCircleQuestion, Play, Redo2, SearchX, Scissors, Settings, ShieldCheck, Sparkles, Undo2, WandSparkles,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { CorpoChat } from '../../../api/destaq'
import type { OpcaoChat, RespostaChat, TipoResposta } from '../../../api/tiposDestaq'
import { Botao } from '../../../components/ui'
import { cx } from '../../../lib/formato'
import { finalMaisPerto } from '../../../lib/destaq/edl.ts'
import { useEditor } from '../editor'
import { mmssCurto } from '../nomes'
import { FEITO, PROPRIOS, fraseDoExemplo, idDoBotao, useAcoes } from './acoes'
import { Opcoes } from './Opcoes'
import { PedidoIA } from './PedidoIA'
import { GRUPO_CORTES, pontoDo } from './pedidos'

export interface PropsCartao {
  resposta: RespostaChat
  pendencia?: string | null
  /** o que já foi respondido (id da opção, "aplicar", "nao", "todas") */
  respondida?: string | null
  responder: (opcao: string) => void
  /** cartão sem pedido guardado no app (desfazer, gerar, IA): só marca */
  marcar: (opcao: string) => void
  frase: string
  agulha?: CorpoChat['agulha']
  selecionado?: string | null
  /** dentro da aba Pedidos: sem moldura própria */
  solto?: boolean
}

const ICONE: Partial<Record<TipoResposta, LucideIcon>> = {
  aplicado: Check, confirmar: MessageCircleQuestion, escolher: ListChecks, completar: MessageCircleQuestion, esperando: Ear, baixar: Download,
  nao_achei: SearchX, nao_sei: CircleHelp, nao_da: Hand, protegido: ShieldCheck, info: Lightbulb, controle: WandSparkles,
}
const semFoco = (e: React.MouseEvent) => e.preventDefault()

const NAO_OUVI: RespostaChat = { tipo: 'nao_achei', resumo: 'Ouvi o vídeo todo e não achei essa fala.', botoes: [{ id: 'aqui', rotulo: 'Pôr no ponto atual' }] }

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
  const { projeto } = useEditor()
  const { pendencia } = x
  // de qual pedido é esta pergunta: quando ela some do projeto, foi respondida em outro lugar ou a fala chegou
  const n = useRef<number | null>(null)
  const pend = pendencia ? projeto.pendencias.find((p) => p.id === pendencia) : undefined
  // a mesma pergunta pode mudar enquanto espera (o app acabou de ouvir a fala, faltou outra coisa): vale sempre a do projeto
  const viva = useRef<RespostaChat | null>(null)
  const acabou = useFalaAcabou((pend?.resposta ?? x.resposta).tipo === 'esperando')
  if (pend) {
    n.current = pend.n
    viva.current = !pend.resposta?.tipo ? null : pend.resposta.tipo === 'esperando' && acabou ? NAO_OUVI : pend.resposta
  }
  const r = (pendencia && viva.current) || x.resposta
  const sumiu = !!pendencia && !pend && n.current !== null && !x.respondida
  const doPedido = sumiu ? projeto.pedidos.find((p) => p.n === n.current && (p.estado === 'aplicado' || p.estado === 'desfeito')) : undefined
  const Icone = doPedido ? Check : ICONE[r.tipo] ?? Lightbulb
  const feito = !!doPedido || (r.tipo === 'aplicado' && r.pedido != null)
  return (
    <div className={cx('dc-toque flex gap-2.5 text-[14px] leading-5 text-texto', !x.solto && 'rounded-card border border-linha bg-painel2/60 px-3 py-2.5')}>
      {!x.solto && <Icone className={cx('mt-0.5 h-4 w-4 shrink-0', feito ? 'text-sucesso' : 'text-texto2')} aria-hidden />}
      <div className="min-w-0 flex-1">
        {doPedido
          ? <Aplicado resposta={{ tipo: 'aplicado', resumo: x.resposta.tipo === 'esperando' ? `Achei e já coloquei. ${doPedido.resumo}` : doPedido.resumo, pedido: doPedido.n, regra: r.regra }} />
          : <Miolo {...x} resposta={r} respondida={x.respondida ?? (sumiu ? 'outro' : null)} />}
      </div>
    </div>
  )
}

function Miolo(x: PropsCartao) {
  const { resposta: r, respondida, responder } = x
  const mais = <Extras {...x} />
  switch (r.tipo) {
    case 'aplicado': return <><Aplicado resposta={r} />{mais}</>
    case 'escolher': return (
      <>
        <Texto>{r.pergunta || r.resumo || 'Qual delas?'}</Texto>
        {respondida ? <Resposta resposta={r} opcao={respondida} /> : (
          <>
            <Opcoes opcoes={r.opcoes ?? []} escolher={responder} acao="Escolher" />
            <Botoes>
              {r.todas && <Botao tam="sm" icone={CheckCheck} onMouseDown={semFoco} onClick={() => responder('todas')}>Em todas</Botao>}
              <Botao tam="sm" variante="fantasma" onMouseDown={semFoco} onClick={() => responder('nao')}>{(r.opcoes?.length ?? 0) > 1 ? 'Nenhuma destas' : 'Não é isso'}</Botao>
            </Botoes>
            {mais}
          </>
        )}
      </>
    )
    case 'confirmar': return (
      <>
        <Entendido resposta={r} />
        {respondida ? <Resposta resposta={r} opcao={respondida} /> : <>
          <Botoes>
            <Botao tam="sm" variante="primario" icone={Check} onMouseDown={semFoco} onClick={() => responder('aplicar')}>Aplicar</Botao>
            <VerCorte resposta={r} />
            <Botao tam="sm" variante="fantasma" onMouseDown={semFoco} onClick={() => responder('nao')}>Não é isso</Botao>
          </Botoes>
          {mais}
        </>}
      </>
    )
    case 'completar': return <Completar {...x} />
    case 'esperando': return (
      <>
        <Texto>{r.resumo}</Texto>
        {respondida ? <Resposta resposta={r} opcao={respondida} /> : x.pendencia && <Botoes><Botao tam="sm" variante="fantasma" onMouseDown={semFoco} onClick={() => responder('nao')}>Deixa pra lá</Botao></Botoes>}
        {mais}
      </>
    )
    case 'baixar': {
      const os = r.opcoes ?? []
      return (
        <>
          <Texto>{r.resumo || r.pergunta || 'Isso ainda não está neste PC.'}</Texto>
          {respondida ? <Resposta resposta={r} opcao={respondida} /> : (
            <>
              {os.length > 1 && <Opcoes opcoes={os} escolher={responder} acao="Baixar e pôr" />}
              <Botoes>
                {os.length <= 1 && <Botao tam="sm" icone={Download} onMouseDown={semFoco} onClick={() => responder(os[0]?.id ?? 'aplicar')}>Baixar e pôr</Botao>}
                <Botao tam="sm" variante="fantasma" onMouseDown={semFoco} onClick={() => responder('nao')}>Agora não</Botao>
              </Botoes>
              {os.length === 1 && os[0].rotulo && <p className="mt-1.5 text-[13px] text-texto2">Vai baixar: {os[0].rotulo}</p>}
              {mais}
            </>
          )}
        </>
      )
    }
    case 'nao_achei': if (x.pendencia) return <NaoAchei {...x} />
      break
  }
  return <><Entendido resposta={r} />{mais}</>
}

/** Tudo o que o app entendeu, antes de qualquer botão: uma linha por mudança, os avisos e a pergunta. Nada fica escondido. */
function Entendido({ resposta: r }: { resposta: RespostaChat }) {
  const linhas = (r.linhas ?? []).filter(Boolean), avisos = (r.avisos ?? []).filter(Boolean)
  // uma linha só, igual ao resumo: não repete
  const lista = linhas.length === 1 && linhas[0].replace(/\.$/, '') === r.resumo.replace(/\.$/, '') ? [] : linhas
  const pergunta = r.pergunta && r.pergunta !== r.resumo ? r.pergunta : ''
  return (
    <>
      {r.resumo && <Texto>{r.resumo}</Texto>}
      {lista.length > 0 && <ul aria-label="O que vai mudar" className="mt-1.5 list-disc space-y-1 pl-[18px] marker:text-texto3">{lista.map((l, k) => <li key={k} className="break-words">{l}</li>)}</ul>}
      {avisos.map((a, k) => <p key={k} className="mt-1.5 flex items-start gap-1.5 text-[13px] leading-5 text-atencao"><Info className="mt-[3px] h-3.5 w-3.5 shrink-0" aria-hidden /><span className="min-w-0 break-words">{a}</span></p>)}
      {pergunta && <p className={cx('break-words', r.resumo && 'mt-1.5')}>{pergunta}</p>}
    </>
  )
}

/** A palavra que o pedido esperava não foi dita: põe onde o vídeo está ou desiste. */
function NaoAchei(x: PropsCartao) {
  const { resposta: r, respondida, responder } = x
  return (
    <>
      <Entendido resposta={r} />
      {respondida ? <Resposta resposta={r} opcao={respondida} />
        : <Extras {...x} depois={<Botao tam="sm" variante="fantasma" onMouseDown={semFoco} onClick={() => responder('nao')}>Deixa pra lá</Botao>} />}
    </>
  )
}

const Texto = ({ children }: { children: React.ReactNode }) => <p className="whitespace-pre-line break-words">{children}</p>
const Botoes = ({ children }: { children: React.ReactNode }) => <div className="mt-2 flex flex-wrap gap-1.5">{children}</div>

/** O que a pessoa escolheu, no lugar dos botões. */
function Resposta({ resposta: r, opcao }: { resposta: RespostaChat; opcao: string }) {
  const { edl } = useEditor()
  const o = r.opcoes?.find((y) => y.id === opcao)
  const nome = (y: OpcaoChat) => y.rotulo || (y.achado ? `${y.video !== undefined && y.inicio !== undefined ? `${mmssCurto(finalMaisPerto(edl, y.video, y.inicio))}, ` : ''}"${[y.antes, y.achado, y.depois].filter(Boolean).join(' ')}"` : 'esta')
  const t = opcao === 'nao' ? 'Deixei de lado' : opcao === 'outro' ? 'Já respondido' : opcao.startsWith('aqui:') ? 'No ponto em que o vídeo estava' : opcao === 'todas' ? 'Em todas' : opcao === 'aplicar' ? 'Pode aplicar' : opcao === 'texto' ? 'Respondido' : o ? nome(o) : 'Respondido'
  return <p className="mt-1.5 flex items-start gap-1.5 text-[13px] leading-5 text-texto2">{opcao !== 'nao' && <Check className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />}<span className="line-clamp-2 min-w-0">{t}</span></p>
}

function Aplicado({ resposta: r }: { resposta: RespostaChat }) {
  const { projeto, edl, controle, irPara, setAba, mandar } = useEditor()
  const p = r.pedido != null ? projeto.pedidos.find((y) => y.n === r.pedido) : undefined
  const desfeito = p?.estado === 'desfeito'
  const ponto = p ? pontoDo(p, projeto, edl) : null
  const onde = ponto && !ponto.fora ? ponto : r.ir_para
  const regra = !desfeito && r.regra?.pergunta_cortes ? projeto.regras.find((y) => y.chave === r.regra!.chave) : undefined
  const [respondeu, setRespondeu] = useState(false)
  const responderRegra = (nos_cortes: boolean) => {
    if (!regra || respondeu) return
    setRespondeu(true)
    mandar([{ op: 'regra.definir', chave: regra.chave, valor: regra.valor, nos_cortes }], { grupo: `${GRUPO_CORTES}${regra.chave}` })
  }
  return (
    <>
      <p className={cx('whitespace-pre-line break-words', desfeito && 'text-texto2 line-through')}>{r.resumo.replace(/^Entendi assim:/, 'Feito:')}</p>
      {p?.por === 'sugestao'
        ? <Botoes><Botao tam="sm" icone={ListChecks} onMouseDown={semFoco} onClick={() => setAba('pedidos')}>Ver a lista</Botao></Botoes>
        : p && (
          <Botoes>
            {desfeito
              ? <><span className="self-center text-[13px] text-texto2">Desfeito</span><Botao tam="sm" variante="fantasma" icone={Redo2} onMouseDown={semFoco} onClick={() => controle.refazer(p.n)}>Refazer</Botao></>
              : <>
                {onde && <Botao tam="sm" icone={Play} onMouseDown={semFoco} onClick={() => irPara(onde.video, onde.s, { antes: 2, tocar: true })}>Ver</Botao>}
                <Botao tam="sm" variante="fantasma" icone={Undo2} onMouseDown={semFoco} onClick={() => controle.desfazer(p.n)}>Desfazer</Botao>
              </>}
          </Botoes>
        )}
      {regra && (regra.nos_cortes == null ? !respondeu && (
        <div className="mt-2.5 border-t border-linha pt-2" role="group" aria-label="Valer também nos cortes automáticos">
          <p>Quer que valha também nos cortes automáticos?</p>
          <Botoes>
            <Botao tam="sm" onMouseDown={semFoco} onClick={() => responderRegra(true)}>Sim</Botao>
            <Botao tam="sm" variante="fantasma" onMouseDown={semFoco} onClick={() => responderRegra(false)}>Só neste vídeo</Botao>
          </Botoes>
        </div>
      ) : <p className="mt-1.5 text-[13px] text-texto2">{regra.nos_cortes ? 'Vale também nos cortes automáticos.' : 'Vale só neste vídeo.'}</p>)}
    </>
  )
}

/** Corte grande: dá para ver o pedaço antes de aceitar. */
function VerCorte({ resposta: r }: { resposta: RespostaChat }) {
  const { irPara } = useEditor()
  const op = r.ops?.find((o) => typeof o.video === 'string' && typeof o.inicio === 'number')
  if (!op) return null
  const corte = op.op === 'trecho.cortar'
  return <Botao tam="sm" icone={corte ? Scissors : Play} onMouseDown={semFoco} onClick={() => irPara(String(op.video), Number(op.inicio), { tocar: true, antes: corte ? 1 : 2 })}>{corte ? 'Ver o pedaço' : 'Ver o ponto'}</Botao>
}

function Completar(x: PropsCartao) {
  const { escreverNoChat } = useEditor()
  const { resposta: r, respondida, responder } = x
  return (
    <>
      <Texto>{r.pergunta || r.resumo}</Texto>
      {respondida ? <Resposta resposta={r} opcao={respondida} /> : <>
        <Botoes>
          <Botao tam="sm" onMouseDown={semFoco} onClick={() => escreverNoChat('')}>Responder</Botao>
          <Botao tam="sm" variante="fantasma" onMouseDown={semFoco} onClick={() => responder('nao')}>Deixa pra lá</Botao>
        </Botoes>
        <Extras {...x} />
      </>}
    </>
  )
}

/** Os botões que o app mandou junto com a resposta, na ordem dele. O que a tela não sabe fazer agora não aparece. */
function Extras(x: PropsCartao & { depois?: React.ReactNode }) {
  const { ia, escreverNoChat, relogio, largura, projeto } = useEditor()
  const nav = useNavigate()
  const { resposta: r, pendencia, respondida, responder, marcar, depois } = x
  const acaoDe = useAcoes({ responderAqui: pendencia ? responder : undefined })
  const [pedindo, setPedindo] = useState(false)
  const [explicou, setExplicou] = useState<'nao_e_placa' | 'nao_e_dado' | null>(null)
  const botoes = (r.botoes ?? []).filter((b, k, l) => l.findIndex((y) => y.id === b.id && y.rotulo === b.rotulo) === k)
  const tem = (id: string) => botoes.find((b) => idDoBotao(b) === id)
  const comuns = botoes.filter((b) => !PROPRIOS.includes(idDoBotao(b))).flatMap((b) => { const a = acaoDe(b); return a ? [{ b, a }] : [] })
  const exemplos = botoes.filter((b) => idDoBotao(b) === 'exemplo').map(fraseDoExemplo).filter(Boolean)
  const pedeIa = ia.pode ? tem('ia') : undefined, placa = tem('nao_e_placa'), dado = tem('nao_e_dado')
  const feito = respondida && !pendencia ? FEITO[respondida] : undefined
  const soltos = comuns.length > 0 || (placa && !explicou) || (dado && !explicou) || (pedeIa && !pedindo) || depois
  return (
    <>
      {feito ? <p role="status" className="mt-1.5 text-[13px] text-texto2">{feito}</p> : soltos && (
        <Botoes>
          {comuns.map(({ b, a }) => <Botao key={b.id} tam="sm" icone={a.icone} disabled={a.pode === false} onMouseDown={semFoco} onClick={() => { if (FEITO[b.id] && !a.repete && !pendencia) marcar(b.id); a.fazer() }}>{b.rotulo || a.rotulo}</Botao>)}
          {placa && !explicou && <Botao tam="sm" onMouseDown={semFoco} onClick={() => { relogio.pausar(); setExplicou('nao_e_placa'); window.dispatchEvent(new Event('destaq:apontar-placa')) }}>{placa.rotulo || 'Não é placa'}</Botao>}
          {dado && !explicou && <Botao tam="sm" onMouseDown={semFoco} onClick={() => setExplicou('nao_e_dado')}>{dado.rotulo || 'Não é dado pessoal'}</Botao>}
          {pedeIa && !pedindo && <Botao tam="sm" icone={Sparkles} onMouseDown={semFoco} onClick={() => setPedindo(true)}>{pedeIa.rotulo || 'Pedir à IA'}</Botao>}
          {depois}
        </Botoes>
      )}
      {explicou === 'nao_e_placa' && <p role="status" className="mt-1.5 text-texto2">Vá até o momento em que o borrão aparece no vídeo, {largura === 'celular' ? 'toque' : 'clique'} nele e confirme "Não é placa".</p>}
      {explicou === 'nao_e_dado' && <div role="status" className="mt-1.5 text-texto2">
        <p>O que o app esconde fica em Configurações, Canal, Privacidade. Confira lá o que está ligado.</p>
        <Botoes><Botao tam="sm" icone={Settings} onClick={() => nav(`/configuracoes?aba=canal${projeto.canal ? `&canal=${encodeURIComponent(projeto.canal)}` : ''}#privacidade`)}>Abrir Privacidade</Botao></Botoes>
      </div>}
      {pedeIa && pedindo && <PedidoIA frase={x.frase || r.guardado?.frase || ''} agulha={x.agulha ?? r.guardado?.agulha ?? null} selecionado={x.selecionado ?? r.guardado?.selecionado ?? null} fechar={() => setPedindo(false)} acabou={() => { if (!pendencia) marcar('ia') }} />}
      {exemplos.length > 0 && !pedindo && !respondida && (
        <div className="mt-2.5"><p className="mb-1 text-[13px] text-texto2">{pedeIa ? 'Ou tente assim:' : 'Tente assim:'}</p>
          <div className="flex flex-col items-start gap-1">{exemplos.map((f) => <Exemplo key={f} frase={f} usar={() => escreverNoChat(f)} />)}</div></div>
      )}
    </>
  )
}

/** Frase pronta: põe no campo, para a pessoa ver e mandar. */
export function Exemplo({ frase, usar, largo }: { frase: string; usar: () => void; largo?: boolean }) {
  return (
    <button type="button" onMouseDown={semFoco} onClick={usar} title="Põe no campo para você conferir e mandar"
      className={cx('min-h-[32px] max-w-full rounded-[10px] border border-linha bg-painel px-2.5 py-1 text-left text-[14px] leading-5 text-texto transition-colors hover:border-linha2 hover:bg-painel3', largo && 'min-h-[40px] w-full px-3 py-2')}>
      <span className="break-words">"{frase}"</span>
    </button>
  )
}
