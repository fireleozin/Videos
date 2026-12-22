// "Gerar vídeo": o botão da barra e o painel curto que ele abre. Enquanto gera, o botão mostra o andamento e dá para
// continuar mexendo; pronto, dá para assistir aqui e leva a Publicar.
import { porcento } from '../../lib/destaq/porcento'
import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { AlertTriangle, CheckCircle2, Clock, Eye, Moon, Play, RotateCcw, Send, ShieldCheck, Smartphone, Square, Tv, Wand2 } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { apiDestaq } from '../../api/destaq'
import type { VideoPronto } from '../../api/destaq'
import { useOferecerAbrirComWindows } from '../../components/FilaNoite'
import { BotaoCelular } from '../../components/EnviarCelular'
import { Video } from '../../components/Midia'
import { useToast } from '../../components/Toast'
import { useToastDesfazer } from '../../components/ToastDesfazer'
import { Aviso, Barra, Botao, ErroCarregar, Esqueleto, Modal, useConfirmar } from '../../components/ui'
import { apiFila } from '../../api/fila'
import { useApp, useCanais } from '../../lib/contexto'
import { useDados } from '../../lib/hooks'
import { cx, faltam } from '../../lib/formato'
import { gravarGuardado, lerGuardado } from '../../lib/guardado'
import { cortados, janelaFinal } from '../../lib/destaq/edl.ts'
import type { ControleProjeto } from '../../lib/destaq/controle'
import type { EstadoRender, PrevisaoGerar } from '../../api/tiposDestaq'
import { Balao } from './Balao'
import { useEditor } from './editor'
import { BotaoReligar } from './EstadosEditor'
import { duracao, fraseNaoBaixou, mmssCurto, nomeItem, plural } from './nomes'
import { BotoesNaoBaixou } from './paineis/NaoBaixou'

type Situacao = 'nada' | 'fila' | 'gerando' | 'erro' | 'pronto' | 'antigo'
/** A versão que está no vídeo pronto. Acabou de gerar: o andamento sabe antes do projeto, que só chega de novo quando muda. */
function qualGerada(render: EstadoRender | null, rev: number, gerada: number | null): number | null {
  return render?.estado === 'pronto' ? Math.max(gerada ?? 0, render.rev ?? rev) : gerada
}
function situacao(render: EstadoRender | null, rev: number, gerada: number | null): Situacao {
  if (render?.estado === 'gerando' || render?.estado === 'fila') return render.estado
  if (render?.estado === 'erro') return 'erro'
  const da = qualGerada(render, rev, gerada)
  return da === null ? 'nada' : da < rev ? 'antigo' : 'pronto'
}
type Indo = 'agora' | 'noite' | 'seguro' | null
type Mandar = (noite: boolean, seguro?: boolean) => Promise<void>
/** o vídeo pronto já tinha sido postado quando a pessoa mandou gerar outro: `rev` = o que estava pronto */
interface Postado { rev: number; quando?: string }
const chavePostado = (id: string) => `destaq-postado:${id}`
const jaPostado = (v: VideoPronto | null) => !!v && (!!v.postado || Object.values(v.postado_em ?? {}).some(Boolean))
/** A versão que está pronta agora veio depois de uma que já foi postada? */
function versaoNova(id: string, gerada: number | null): Postado | null {
  const x = gerada === null ? null : lerGuardado<Postado | null>(chavePostado(id), null)
  return x && gerada! > x.rev ? x : null
}
const diaMes = (iso?: string) => { const d = iso ? new Date(iso) : null; return d && !isNaN(+d) ? ` em ${d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' })}` : '' }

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
  const { mostrar: avisarPronto, fechar: fecharAviso, elemento: aviso } = useToastDesfazer(9000)
  const { mandar } = useMandarGerar()
  const ancora = useRef<HTMLSpanElement>(null)
  const [aberto, setAberto] = useState(false)
  const [assistindo, setAssistindo] = useState(false)
  const celular = largura === 'celular'
  const s = situacao(render, projeto.rev, projeto.rev_gerada)
  const pct = porcento(render?.progresso)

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
  useEffect(() => { if (aberto) fecharAviso() }, [aberto, fecharAviso])
  useEffect(() => {
    const acabou = antes.current === 'gerando' && !comPainel.current
    if (acabou && render?.estado === 'pronto') {
      if ((render.rev ?? projeto.rev) < projeto.rev) avisarPronto('Vídeo pronto, sem o que você mudou depois.', () => void mandar(false), { rotulo: 'Gerar de novo', icone: RotateCcw })
      else if (versaoNova(projeto.id, qualGerada(render, projeto.rev, projeto.rev_gerada))) avisarPronto('Versão nova pronta. A de antes já foi postada.', () => setAberto(true), { rotulo: 'Ver', icone: Eye })
      else avisarPronto('Vídeo pronto. Está em Publicar e aqui no projeto.', () => setAssistindo(true), { rotulo: 'Assistir', icone: Play })
    }
    if (acabou && render?.estado === 'erro') toast.erro('O vídeo não saiu. Clique em "Não gerou" para ver o motivo.')
    antes.current = render?.estado
  }, [render?.estado, toast]) // eslint-disable-line react-hooks/exhaustive-deps

  const cara: Record<Situacao, { rotulo: string; icone?: LucideIcon; cor?: string; principal?: boolean }> = {
    nada: { rotulo: celular ? 'Gerar' : 'Gerar vídeo', principal: true },
    antigo: { rotulo: celular ? 'Gerar' : 'Gerar de novo', principal: true },
    fila: { rotulo: 'Na fila', icone: Clock },
    gerando: { rotulo: celular ? `${pct}%` : `Gerando ${pct}%` },
    pronto: { rotulo: celular ? 'Pronto' : 'Vídeo pronto', icone: CheckCircle2, cor: '[&>svg]:text-sucesso' },
    erro: { rotulo: 'Não gerou', icone: AlertTriangle, cor: '[&>svg]:text-erro' },
  }
  const c = cara[s]
  const abre = { 'aria-expanded': aberto, 'aria-haspopup': 'dialog' as const, onMouseDown: (e: React.MouseEvent) => e.preventDefault(), onClick: () => setAberto(!aberto) }
  const barra = s === 'gerando' && <span className="absolute inset-x-0 bottom-0 h-[3px] bg-painel3" aria-hidden><span className="block h-full bg-primario transition-[width] duration-700" style={{ width: `${pct}%` }} /></span>
  return (
    <span ref={ancora} className="inline-flex shrink-0" data-gerar={s}>
      {/* no celular o toque tem 44 px e o desenho, 36: a barra tem só 48 */}
      {celular ? <Botao variante="fantasma" tam="sm" {...abre} className="num !h-11 !border-0 !bg-transparent !p-0">
        <span className={cx('relative inline-flex h-9 items-center gap-1.5 overflow-hidden rounded-[10px] px-2.5', c.principal ? 'bg-primario text-primario-texto' : 'border border-linha2 bg-painel2 text-texto', c.cor)}>{c.icone && <c.icone className="h-4 w-4 shrink-0" aria-hidden />}{c.rotulo}{barra}</span>
      </Botao> : <Botao variante={c.principal ? 'primario' : 'secundario'} tam="sm" icone={c.icone} {...abre}
        className={cx('num relative overflow-hidden', c.cor)}>
        {c.rotulo}{barra}
      </Botao>}
      <span className="sr-only" role="status">{s === 'gerando' ? `Gerando o vídeo${pct >= 50 ? ', mais da metade' : ''}` : s === 'pronto' ? 'Vídeo pronto' : ''}</span>
      {aberto && <Balao ancora={ancora} fechar={() => setAberto(false)} rotulo="Gerar vídeo" largura={380}><PainelGerar s={s} pct={pct} fechar={() => setAberto(false)} assistir={() => { setAberto(false); setAssistindo(true) }} /></Balao>}
      {assistindo && <JanelaPronto fechar={() => setAssistindo(false)} antigo={s === 'antigo'} />}
      {aviso}
    </span>
  )
}

const linkVideo = (id: string) => `/lotes/${encodeURIComponent(id)}`
const linkPublicar = (id: string) => `/publicar?lote=${encodeURIComponent(id)}&item=E1`

/** O vídeo pronto, tocando sem sair do editor. */
function JanelaPronto({ fechar, antigo }: { fechar: () => void; antigo: boolean }) {
  const { projeto, id, relogio } = useEditor()
  useEffect(() => relogio.pausar(), [relogio])
  return <VerPronto id={id} nome={projeto.nome} vertical={projeto.formato === 'vertical'} antigo={antigo} fechar={fechar} />
}
/** Também na lista de projetos, no cartão marcado "Pronto" (lá ainda não se sabe se está em pé). */
export function VerPronto({ id, nome, vertical, antigo, fechar }: { id: string; nome: string; vertical?: boolean; antigo?: boolean; fechar: () => void }) {
  const nav = useNavigate()
  const { dados, carregando, erro, recarregar } = useDados(() => apiDestaq.pronto(id), [id])
  const alto = 'max-[999px]:!h-11'
  const quadro = vertical === undefined ? 'mx-auto h-[min(58dvh,720px)] w-full' : vertical ? 'mx-auto aspect-[9/16] h-[min(58dvh,720px)] w-auto' : 'aspect-video w-full'
  return (
    <Modal aberto fechar={fechar} titulo={nome} largura={vertical ? 'max-w-[440px]' : 'max-w-4xl'}>
      {dados ? <div className="overflow-hidden rounded-xl bg-black"><Video src={dados.url} poster={dados.miniatura_url} controls autoPlay playsInline className={quadro} textoSem="Vídeo pronto" /></div>
        : carregando ? <Esqueleto className={quadro} />
          : <ErroCarregar compacto titulo="Não consegui abrir o vídeo" erro={erro ?? 'O arquivo do vídeo pronto não está mais no lugar. Gere de novo.'} tentar={recarregar} />}
      {antigo && <p className="mt-3 text-[13px] leading-5 text-texto2">Este vídeo é de antes das suas últimas mudanças.</p>}
      <div className="mt-4 flex flex-wrap justify-end gap-2">
        {dados && <BotaoCelular lote={id} item={dados.item_id} titulo={nome} tam="md" className={alto} />}
        <Botao variante="primario" icone={Send} className={alto} onClick={() => nav(linkPublicar(id))}>Publicar</Botao>
      </div>
    </Modal>
  )
}

function PainelGerar({ s, pct, fechar, assistir }: { s: Situacao; pct: number; fechar: () => void; assistir: () => void }) {
  const { projeto, render, id, largura } = useEditor()
  const nav = useNavigate()
  const { mandar, indo } = useMandarGerar()
  const { parar, parando } = useParar()
  const alto = largura === 'celular' ? '!h-11' : undefined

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
        <p className="mt-3 text-[13px] leading-5 text-texto2">{s === 'fila' ? `${ENTRA_TUDO} Deixe o app aberto e o PC na tomada.` : 'Pode continuar mexendo ou fechar esta tela: o app avisa quando terminar.'}</p>
        {mudou && <Aviso className="mt-3" titulo="Você mudou coisas depois de mandar gerar">Este vídeo sai como estava antes. Quando ele terminar, é só gerar de novo.</Aviso>}
        <div className="mt-4 flex flex-wrap justify-end gap-2">
          <Botao className={alto} icone={Square} carregando={parando} disabled={indo !== null} onClick={() => void parar(s === 'fila')}>{s === 'fila' ? 'Tirar da fila' : 'Parar'}</Botao>
          {s === 'fila' && <Botao className={alto} icone={Wand2} carregando={indo === 'agora'} disabled={parando} onClick={() => void mandar(false)}>Gerar agora</Botao>}
        </div>
      </>
    )
  }
  const nova = s === 'pronto' ? versaoNova(id, qualGerada(render, projeto.rev, projeto.rev_gerada)) : null
  if (s === 'pronto') return (
    <>
      <Titulo icone={CheckCircle2}>{nova ? 'Versão nova pronta' : 'Vídeo pronto'}</Titulo>
      <p className="mt-1.5 text-[13px] leading-5 text-texto2">{nova ? `A de antes já foi postada${diaMes(nova.quando)}. Esta só vai para as redes se você publicar de novo.` : 'Está em Publicar e aqui no projeto. Se mudar alguma coisa aqui, dá para gerar de novo.'}</p>
      <div className="mt-4 flex flex-wrap justify-end gap-2">
        <Botao icone={Eye} className={alto} onClick={() => { fechar(); nav(linkVideo(id)) }}>Ver o vídeo</Botao>
        <Botao variante="primario" icone={Send} className={alto} onClick={() => nav(linkPublicar(id))}>{nova ? 'Publicar de novo' : 'Publicar'}</Botao>
      </div>
    </>
  )
  return (
    <>
      {s === 'erro' && <Aviso tipo="erro" className="mb-4" titulo="O vídeo não saiu">{render?.mensagem || 'Algo deu errado no meio. O projeto está inteiro: é só tentar de novo.'}</Aviso>}
      {s === 'antigo' && (
        <div className="mb-4 flex items-center gap-3 rounded-xl border border-linha bg-painel2/60 px-3.5 py-2.5">
          <p className="min-w-0 flex-1 text-[13px] leading-5 text-texto2">Já existe um vídeo pronto, de antes das últimas mudanças.</p>
          <Botao tam="sm" icone={Eye} className={alto} onClick={assistir}>Ver</Botao>
        </div>
      )}
      <AntesDeGerar s={s} mandar={mandar} indo={indo} fechar={fechar} />
    </>
  )
}
const Titulo = ({ children, icone: Icone }: { children: ReactNode; icone?: LucideIcon }) => <h3 className="flex items-center gap-2 text-[15px] font-semibold text-texto">{Icone && <Icone className="h-[18px] w-[18px] text-sucesso" aria-hidden />}{children}</h3>

/** O app diz quanto leva e o que não vai entrar. Sem resposta (app fechado), fica o que a tela já sabe. */
function AntesDeGerar({ fechar, ...b }: { s: Situacao; fechar: () => void } & ReturnType<typeof useMandarGerar>) {
  const { id, projeto } = useEditor()
  const { dados } = useDados(() => apiDestaq.previsaoDeGerar(id), [id, projeto.rev])
  return (
    <>
      <Resumo fechar={fechar} avisos={dados?.avisos ?? []} />
      <Botoes {...b} previsao={dados} />
    </>
  )
}

function useMandarGerar() {
  const { id, controle, projeto, render } = useEditor()
  const toast = useToast()
  const oferecer = useOferecerAbrirComWindows()
  const [indo, setIndo] = useState<Indo>(null)
  const ocupado = useRef(false)
  async function mandar(aNoite: boolean, seguro = false) {
    if (ocupado.current) return
    ocupado.current = true
    setIndo(aNoite ? 'noite' : seguro ? 'seguro' : 'agora')
    try {
      if (!(await tudoSalvo(controle))) { toast.erro('Suas últimas mudanças ainda não chegaram ao app. Espere um pouco e tente de novo.'); return }
      // gerar por cima de um vídeo já postado: quando o novo ficar pronto, a tela lembra disso
      const era = qualGerada(render, projeto.rev, projeto.rev_gerada), v = era === null ? null : await apiDestaq.pronto(id).catch(() => null)
      if (era !== null && jaPostado(v)) gravarGuardado(chavePostado(id), { rev: era, quando: v?.postado_quando } satisfies Postado)
      await apiDestaq.gerar(id, aNoite, null, seguro)
      await controle.consultar()
      if (aNoite) await oferecer()
    } catch (e) { toast.erro(e) } finally { ocupado.current = false; setIndo(null) }
  }
  return { mandar, indo }
}

function useParar() {
  const { id, controle } = useEditor()
  const toast = useToast()
  const confirmar = useConfirmar()
  const [parando, setParando] = useState(false)
  async function parar(naFila: boolean) {
    if (!(await confirmar(naFila
      ? { titulo: 'Tirar este vídeo da fila?', texto: 'Ele não vai ser gerado. O projeto continua como está.', confirmar: 'Tirar da fila' }
      : { titulo: 'Parar de gerar?', texto: 'O que já foi feito deste vídeo se perde, e gerar de novo começa do zero. O projeto continua como está.', confirmar: 'Parar', perigo: true }))) return
    setParando(true)
    try {
      await apiDestaq.pararDeGerar(id)
      await controle.consultar()
      toast.info(naFila ? 'Saiu da fila.' : 'Parei de gerar.')
    } catch (e) { toast.erro(e) } finally { setParando(false) }
  }
  return { parar, parando }
}

const ENTRA_TUDO = 'Entra tudo o que você mudar até o vídeo começar a ser montado.'
const uns = (s: number) => { const m = Math.round(s / 60); return m < 1 ? 'menos de 1 min' : m === 1 ? '1 min' : m < 60 ? `uns ${m} min` : `umas ${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ''}` }

/** Quanto leva, se tem vídeo na frente e quando é "à noite". */
function Tempo({ previsao, semNoite }: { previsao?: PrevisaoGerar; semNoite?: boolean }) {
  const { id } = useEditor()
  const { atividade } = useApp()
  const { dados: noite } = useDados(() => apiFila.ver(), [])
  const naFrente = (atividade?.trabalhos ?? []).filter((t) => t.tipo === 'renderizacao' && t.lote !== id)
  const espera = naFrente.reduce((s, t) => s + (t.eta_s ?? NaN), 0)
  const agora = [
    previsao?.previsao_s ? `Agora: leva ${uns(previsao.previsao_s)} neste PC${previsao.aprendido ? '' : ' (aproximado)'}.` : 'Agora: o tempo aparece assim que começar.',
    naFrente.length > 0 && (naFrente.length === 1 ? 'Tem outro vídeo na frente: ' : `Tem ${naFrente.length} vídeos na frente: `) + (espera >= 0 ? `começa em ${uns(espera)}.` : 'começa quando terminar.'),
  ].filter(Boolean).join(' ')
  return (
    <ul className="num mt-4 space-y-1.5 text-[13px] leading-[18px] text-texto2" aria-label="Quanto tempo leva">
      <li className="flex gap-2"><Clock className="mt-px h-4 w-4 shrink-0" aria-hidden />{agora}</li>
      {!semNoite && <li className="flex gap-2"><Moon className="mt-px h-4 w-4 shrink-0" aria-hidden />À noite: começa {noite?.comeca ?? 'de madrugada'}, com o PC ligado e o app aberto.</li>}
    </ul>
  )
}

function Botoes({ s, mandar, indo, previsao }: { s: Situacao; previsao?: PrevisaoGerar; mandar: Mandar; indo: Indo }) {
  const { edl, salvar, ocupado, largura } = useEditor()
  const celular = largura === 'celular'
  const semVideo = edl.total_final <= 0, fechado = salvar === 'esperando_app'
  return (
    <>
      {!semVideo && !fechado && <Tempo previsao={previsao} semNoite={s === 'erro'} />}
      <div className={cx('mt-4 flex flex-wrap justify-end', s === 'erro' ? 'gap-1.5 [&>button]:px-3' : 'gap-2')}>
        {/* deu erro: o outro jeito de tentar entra no lugar do "à noite", que erraria igual */}
        {s === 'erro' ? <Botao icone={ShieldCheck} className={cx(celular && '!h-11 flex-1')} disabled={semVideo || fechado || indo === 'agora'} carregando={indo === 'seguro'} onClick={() => void mandar(false, true)}>Gerar no modo seguro</Botao>
          : <Botao icone={Moon} className={cx(celular && '!h-11 flex-1')} disabled={semVideo || fechado || indo === 'agora'} carregando={indo === 'noite'} onClick={() => void mandar(true)}>Gerar à noite</Botao>}
        <Botao variante="primario" icone={s === 'erro' ? RotateCcw : Wand2} className={cx(celular && '!h-11 flex-1')} disabled={semVideo || fechado || indo === 'noite' || indo === 'seguro'} carregando={indo === 'agora'} onClick={() => void mandar(false)}>
          {s === 'erro' ? 'Tentar de novo' : s === 'antigo' ? 'Gerar de novo' : 'Gerar agora'}
        </Botao>
      </div>
      {s === 'erro' && !semVideo && !fechado && <p className="mt-2.5 text-[13px] leading-[18px] text-texto2"><span className="font-medium text-texto">Modo seguro:</span> usa só o processador e demora mais. Tudo o que você pôs continua no vídeo.</p>}
      <p className="mt-2.5 text-[12px] leading-4 text-texto2">{semVideo ? 'Não sobrou vídeo para gerar: devolva algum pedaço.' : fechado ? (ocupado ? 'O app está ocupado. Dá para gerar assim que as suas mudanças entrarem.' : 'O app está fechado. Abra pelo atalho Destaq para gerar.') : ENTRA_TUDO}</p>
    </>
  )
}

/** Como o vídeo vai sair e o que fica de fora. */
function Resumo({ fechar, avisos: doApp }: { fechar: () => void; avisos: string[] }) {
  const { projeto, preparo, edl, setAba, largura } = useEditor()
  const { canalDe } = useCanais()
  const alto = largura === 'celular' ? '!h-11' : undefined
  const vertical = projeto.formato === 'vertical'
  const ouvindo = new Set(projeto.pedidos.filter((p) => p.estado === 'esperando').map((p) => p.n))
  const semResposta = new Set([...projeto.pedidos.filter((p) => p.estado === 'pendente').map((p) => p.n), ...projeto.pendencias.map((p) => p.n)].filter((n) => !ouvindo.has(n))).size
  const baixando = projeto.itens.filter((i) => i.ligado && i.estado === 'esperando')
  const falharam = projeto.itens.filter((i) => i.ligado && i.estado === 'erro')
  // o que não baixou já está na lista, com os botões: o aviso do app sobre isso seria o mesmo recado duas vezes
  const avisos = falharam.length ? doApp.filter((x) => !/n[ãa]o (baix|veio|chegou)/i.test(x)) : doApp
  const usados = new Set(projeto.trechos.map((t) => t.video))
  const sumidos = projeto.videos.filter((v) => usados.has(v.id) && (v.sumiu || preparo[v.id]?.arquivo === 'sumiu'))
  const nomes = baixando.slice(0, 2).map((i) => `"${nomeItem(i)}"`).join(' e ') + (baixando.length > 2 ? ` e mais ${baixando.length - 2}` : '')
  const fora: { chave: string; texto: string; /** dois botões: descem para a linha de baixo quando não cabem */ larga?: boolean; acao?: ReactNode }[] = [
    ...sumidos.map((v) => ({ chave: v.id, texto: `O vídeo ${v.nome} mudou de lugar.`, acao: <BotaoReligar video={v} /> })),
    ...(semResposta ? [{ chave: 'pend', texto: semResposta === 1 ? '1 pedido espera a sua resposta no chat.' : `${semResposta} pedidos esperam a sua resposta no chat.`,
      acao: <Botao tam="sm" className={alto} onClick={() => { if (largura !== 'pc') setAba('chat'); fechar() }}>Ver no chat</Botao> }] : []),
    ...(ouvindo.size ? [{ chave: 'ouv', texto: ouvindo.size === 1 ? '1 pedido espera o app terminar de ouvir o vídeo.' : `${ouvindo.size} pedidos esperam o app terminar de ouvir o vídeo.` }] : []),
    ...falharam.map((i) => ({ chave: i.id, texto: fraseNaoBaixou(nomeItem(i)), larga: true, acao: <BotoesNaoBaixou item={i} depois={fechar} /> })),
    // o app já conta o que está baixando
    ...(baixando.length && !avisos.some((x) => /baixando/i.test(x)) ? [{ chave: 'baix', texto: `${nomes} ${baixando.length === 1 ? 'ainda está baixando' : 'ainda estão baixando'}.` }] : []),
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
      <OQueVai fechar={fechar} />
      {fora.length + avisos.length > 0 && (
        <section className="mt-4">
          <h4 className="flex items-center gap-1.5 text-[13px] font-medium text-texto"><AlertTriangle className="h-4 w-4 text-atencao" aria-hidden />{fora.length ? 'O que não vai entrar' : 'Antes de gerar'}</h4>
          <ul className="mt-1.5 divide-y divide-linha">
            {avisos.map((x) => <li key={x} data-aviso className="flex min-h-10 items-center py-1.5 text-[13px] leading-[18px] text-texto2 [overflow-wrap:anywhere]">{x}</li>)}
            {fora.map((x) => <li key={x.chave} className={cx('flex min-h-10 items-center py-1.5', x.larga ? 'flex-wrap gap-x-1.5 gap-y-2' : 'gap-3')}><span className={cx('text-[13px] leading-[18px] text-texto2 [overflow-wrap:anywhere]', x.larga ? 'w-full' : 'min-w-0 flex-1')}>{x.texto}</span>{x.acao}</li>)}
          </ul>
        </section>
      )}
    </>
  )
}
/** O que entra no vídeo, tirado do projeto: tocar numa linha leva ao lugar. */
function OQueVai({ fechar }: { fechar: () => void }) {
  const { projeto, edl, relogio, largura } = useEditor()
  const textos = projeto.itens.flatMap((i) => { const j = i.tipo === 'texto' && i.ligado ? janelaFinal(edl, i) : null; return j ? [{ id: i.id, texto: (i.texto ?? '').replace(/\s+/g, ' '), em: j[0] }] : [] }).sort((a, b) => a.em - b.em)
  const musicas = projeto.musicas.flatMap((m) => { const j = m.ligado ? janelaFinal(edl, m) : null; return j ? [{ id: m.id, nome: m.nome || 'Música', em: j[0] }] : [] })
  const cortes = cortados(projeto, edl), tirou = cortes.reduce((s, c) => s + c.fim - c.inicio, 0)
  const legenda = projeto.regras.find((r) => r.chave === 'legenda.ligada')?.valor !== false
  const MOSTRA = 3, linhas: { chave: string; nome: string; texto: string; em?: number }[] = [
    ...textos.slice(0, MOSTRA).map((x) => ({ chave: x.id, nome: 'Texto', texto: `“${x.texto}”`, em: x.em })),
    ...(textos.length > MOSTRA ? [{ chave: 'mais', nome: '', texto: `e mais ${plural(textos.length - MOSTRA, 'texto', 'textos')}` }] : []),
    ...musicas.map((x) => ({ chave: x.id, nome: 'Música', texto: x.nome, em: x.em })),
    ...(cortes.length ? [{ chave: 'cortes', nome: 'Saiu', texto: `${plural(cortes.length, 'pedaço', 'pedaços')}, ${duracao(tirou)}`, em: cortes[0].final }] : []),
    { chave: 'legenda', nome: 'Legenda', texto: legenda ? 'ligada' : 'desligada' },
  ]
  const alto = largura === 'celular' ? 'min-h-11' : 'min-h-8'
  return (
    <section className="mt-4" aria-label="O que vai no vídeo">
      <h4 className="text-[13px] font-medium text-texto">O que vai no vídeo</h4>
      <ul className="mt-1">
        {linhas.map((x) => {
          const miolo = <><span className="w-14 shrink-0 text-texto2">{x.nome}</span><span className="min-w-0 flex-1 truncate text-texto">{x.texto}</span>{x.em !== undefined && <span className="num shrink-0 text-texto2">{mmssCurto(x.em)}</span>}</>
          return <li key={x.chave}>{x.em === undefined ? <span className="flex min-h-8 items-center gap-2 text-[13px]">{miolo}</span>
            : <button type="button" title="Ir para este ponto" onClick={() => { relogio.pausar(); relogio.ir(x.em! + 0.05); fechar() }} className={cx('-mx-2 flex w-[calc(100%+16px)] items-center gap-2 rounded-lg px-2 text-left text-[13px] hover:bg-painel2', alto)}>{miolo}</button>}</li>
        })}
      </ul>
    </section>
  )
}
const Dado = ({ nome, children }: { nome: string; children: ReactNode }) => (
  <div className="rounded-xl border border-linha bg-painel2/60 px-3 py-2"><dt className="text-[12px] text-texto2">{nome}</dt><dd className="mt-0.5 flex items-center gap-1.5 text-[15px] font-semibold text-texto">{children}</dd></div>
)
