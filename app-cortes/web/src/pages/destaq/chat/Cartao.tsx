// Um cartão de resposta do app. Serve à conversa e aos pedidos à espera da aba Pedidos.
import { useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  CalendarClock, Check, CheckCheck, CircleHelp, Download, Ear, Eye, Film, Hand, Lightbulb, ListChecks, MessageCircleQuestion, Play, Redo2, SearchX, Scissors, ShieldCheck, Sparkles, Undo2, WandSparkles,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { CorpoChat } from '../../../api/destaq'
import type { BotaoChat, OpcaoChat, RespostaChat, TipoResposta } from '../../../api/tiposDestaq'
import { Botao } from '../../../components/ui'
import { cx } from '../../../lib/formato'
import { finalMaisPerto } from '../../../lib/destaq/edl.ts'
import { useEditor } from '../editor'
import { mmssCurto } from '../nomes'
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

export function Cartao(x: PropsCartao) {
  const { projeto } = useEditor()
  const { resposta: r, pendencia } = x
  // de qual pedido é esta pergunta: quando ela some do projeto, foi respondida em outro lugar ou a fala chegou
  const n = useRef<number | null>(null)
  const pend = pendencia ? projeto.pendencias.find((p) => p.id === pendencia) : undefined
  if (pend) n.current = pend.n
  const sumiu = !!pendencia && !pend && n.current !== null && !x.respondida
  const doPedido = sumiu ? projeto.pedidos.find((p) => p.n === n.current && p.estado === 'aplicado') : undefined
  const Icone = ICONE[r.tipo] ?? Lightbulb
  const feito = r.tipo === 'aplicado' && r.pedido != null
  return (
    <div className={cx('dc-toque flex gap-2.5 text-[14px] leading-5 text-texto', !x.solto && 'rounded-card border border-linha bg-painel2/60 px-3 py-2.5')}>
      {!x.solto && <Icone className={cx('mt-0.5 h-4 w-4 shrink-0', feito ? 'text-sucesso' : 'text-texto2')} aria-hidden />}
      <div className="min-w-0 flex-1">
        {doPedido
          ? <Aplicado resposta={{ tipo: 'aplicado', resumo: `Achei e já coloquei. ${doPedido.resumo}`, pedido: doPedido.n }} />
          : <Miolo {...x} respondida={x.respondida ?? (sumiu ? 'outro' : null)} />}
      </div>
    </div>
  )
}

function Miolo(x: PropsCartao) {
  const { ia } = useEditor()
  const { resposta: r, respondida, responder } = x
  switch (r.tipo) {
    case 'aplicado': return <Aplicado resposta={r} />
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
          </>
        )}
      </>
    )
    case 'confirmar': return (
      <>
        <Texto>{r.resumo}</Texto>
        {respondida ? <Resposta resposta={r} opcao={respondida} /> : (
          <Botoes>
            <Botao tam="sm" variante="primario" icone={Check} onMouseDown={semFoco} onClick={() => responder('aplicar')}>Aplicar</Botao>
            <VerCorte resposta={r} />
            <Botao tam="sm" variante="fantasma" onMouseDown={semFoco} onClick={() => responder('nao')}>Não é isso</Botao>
          </Botoes>
        )}
      </>
    )
    case 'completar': return <Completar {...x} />
    case 'esperando': return (
      <>
        <Texto>{r.resumo}</Texto>
        {respondida ? <Resposta resposta={r} opcao={respondida} /> : x.pendencia && <Botoes><Botao tam="sm" variante="fantasma" onMouseDown={semFoco} onClick={() => responder('nao')}>Deixa pra lá</Botao></Botoes>}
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
            </>
          )}
        </>
      )
    }
    case 'controle': return <Controle {...x} />
    case 'protegido': return <Protegido {...x} />
    default: return (
      <>
        <Texto>{r.resumo || r.pergunta}</Texto>
        <BotoesSoltos {...x} botoes={(r.botoes ?? []).filter((b) => b.id !== 'ia' || ia.pode)} />
      </>
    )
  }
}

const Texto = ({ children }: { children: React.ReactNode }) => <p className="whitespace-pre-line break-words">{children}</p>
const Botoes = ({ children }: { children: React.ReactNode }) => <div className="mt-2 flex flex-wrap gap-1.5">{children}</div>

/** O que a pessoa escolheu, no lugar dos botões. */
function Resposta({ resposta: r, opcao }: { resposta: RespostaChat; opcao: string }) {
  const { edl } = useEditor()
  const o = r.opcoes?.find((y) => y.id === opcao)
  const nome = (y: OpcaoChat) => y.rotulo || (y.achado ? `${y.video !== undefined && y.inicio !== undefined ? `${mmssCurto(finalMaisPerto(edl, y.video, y.inicio))}, ` : ''}"${[y.antes, y.achado, y.depois].filter(Boolean).join(' ')}"` : 'esta')
  const t = opcao === 'nao' ? 'Deixei de lado' : opcao === 'outro' ? 'Já respondido' : opcao === 'todas' ? 'Em todas' : opcao === 'aplicar' ? 'Pode aplicar' : opcao === 'texto' ? 'Respondido' : o ? nome(o) : 'Respondido'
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
      {respondida ? <Resposta resposta={r} opcao={respondida} /> : (
        <Botoes>
          <Botao tam="sm" onMouseDown={semFoco} onClick={() => escreverNoChat('')}>Responder</Botao>
          <Botao tam="sm" variante="fantasma" onMouseDown={semFoco} onClick={() => responder('nao')}>Deixa pra lá</Botao>
        </Botoes>
      )}
    </>
  )
}

function Controle(x: PropsCartao) {
  const { controle, podeDesfazer, podeRefazer, verMomento } = useEditor()
  const nav = useNavigate()
  const { resposta: r, respondida, marcar } = x
  const ACOES: Record<string, { rotulo: string; icone: LucideIcon; feito: string; pode?: boolean; fazer: () => void }> = {
    desfazer: { rotulo: 'Desfazer', icone: Undo2, feito: 'Desfeito.', pode: podeDesfazer, fazer: () => controle.desfazer() },
    refazer: { rotulo: 'Refazer', icone: Redo2, feito: 'Refeito.', pode: podeRefazer, fazer: () => controle.refazer() },
    gerar: { rotulo: 'Gerar vídeo', icone: Film, feito: 'Abri o Gerar vídeo.', fazer: () => window.dispatchEvent(new Event('destaq:gerar')) },
    ver: { rotulo: 'Ver este momento', icone: Eye, feito: 'Preparando os 10 segundos.', fazer: verMomento },
    sugerir: { rotulo: 'Sugerir pra mim', icone: WandSparkles, feito: 'As ideias estão logo abaixo.', fazer: () => void controle.sugerir().catch(() => {}) },
    publicar: { rotulo: 'Ir para Publicar', icone: CalendarClock, feito: 'Abri o Publicar.', fazer: () => nav('/publicar') },
  }
  const botoes = (r.botoes ?? []).filter((b) => ACOES[b.id])
  const feito = respondida ? ACOES[respondida]?.feito : undefined
  return (
    <>
      <Texto>{r.resumo}</Texto>
      {feito ? <p className="mt-1.5 text-[13px] text-texto2">{feito}</p> : (
        <Botoes>{botoes.map((b) => { const a = ACOES[b.id]; return <Botao key={b.id} tam="sm" icone={a.icone} disabled={a.pode === false} onMouseDown={semFoco} onClick={() => { marcar(b.id); a.fazer() }}>{b.rotulo || a.rotulo}</Botao> })}</Botoes>
      )}
    </>
  )
}

function Protegido(x: PropsCartao) {
  const { relogio, largura } = useEditor()
  const { resposta: r } = x
  const [explicou, setExplicou] = useState(false)
  const placa = r.botoes?.some((b) => b.id.startsWith('nao_e'))
  return (
    <>
      <Texto>{r.resumo}</Texto>
      {placa && !explicou && (
        <Botoes><Botao tam="sm" onMouseDown={semFoco} onClick={() => { relogio.pausar(); setExplicou(true); window.dispatchEvent(new Event('destaq:apontar-placa')) }}>Não é placa</Botao></Botoes>
      )}
      {placa && explicou && <p role="status" className="mt-1.5 text-texto2">{largura === 'celular' ? 'Toque' : 'Clique'} na parte borrada, no vídeo, e confirme "Não é placa".</p>}
      <BotoesSoltos {...x} botoes={(r.botoes ?? []).filter((b) => !b.id.startsWith('nao_e'))} />
    </>
  )
}

/** Exemplos ("exemplo:<frase>"), pedir à IA e atalhos do app. */
function BotoesSoltos(x: PropsCartao & { botoes: BotaoChat[] }) {
  const { escreverNoChat } = useEditor()
  const [ia, setIa] = useState(false)
  const pedeIa = x.botoes.find((b) => b.id === 'ia')
  const exemplos = x.botoes.filter((b) => b.id.startsWith('exemplo:'))
  const outros = x.botoes.filter((b) => b.id !== 'ia' && !b.id.startsWith('exemplo:'))
  if (!x.botoes.length) return null
  return (
    <>
      {outros.length > 0 && <Controle {...x} resposta={{ tipo: 'controle', resumo: '', botoes: outros }} />}
      {pedeIa && !ia && <Botoes><Botao tam="sm" icone={Sparkles} onMouseDown={semFoco} onClick={() => setIa(true)}>{pedeIa.rotulo || 'Pedir à IA'}</Botao></Botoes>}
      {pedeIa && ia && <PedidoIA frase={x.frase} agulha={x.agulha ?? null} selecionado={x.selecionado ?? null} fechar={() => setIa(false)} acabou={() => x.marcar('ia')} />}
      {exemplos.length > 0 && !ia && (
        <div className="mt-2.5"><p className="mb-1 text-[13px] text-texto2">{pedeIa ? 'Ou tente assim:' : 'Tente assim:'}</p>
          <div className="flex flex-col items-start gap-1">{exemplos.map((b) => <Exemplo key={b.id} frase={b.id.slice(8)} usar={() => escreverNoChat(b.id.slice(8))} />)}</div></div>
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
