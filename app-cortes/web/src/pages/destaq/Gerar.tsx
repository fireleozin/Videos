// "Gerar vídeo": o botão da barra e o painel curto que ele abre. Enquanto gera, o botão mostra o andamento e dá para
// continuar mexendo; pronto, dá para assistir aqui e leva a Publicar.
import { porcento } from '../../lib/destaq/porcento'
import { useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode, RefObject } from 'react'
import { AlertTriangle, Check, CheckCircle2, ChevronDown, Clock, Download, Eye, Moon, Play, RotateCcw, Send, ShieldAlert, ShieldCheck, Smartphone, Square, Tv, Wand2 } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { apiDestaq } from '../../api/destaq'
import type { VideoPronto } from '../../api/destaq'
import { useOferecerAbrirComWindows } from '../../components/FilaNoite'
import { toque } from '../../components/CampoPedido'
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
import { cortados, finalMaisPerto, janelaFinal } from '../../lib/destaq/edl.ts'
import type { Edl } from '../../lib/destaq/edl.ts'
import type { ControleProjeto } from '../../lib/destaq/controle'
import type { EstadoRender, PrevisaoGerar, Projeto } from '../../api/tiposDestaq'
import { Balao } from './Balao'
import { mostrarCartao } from './Chat'
import { dentroDe, useEditor } from './editor'
import { BotaoReligar } from './EstadosEditor'
import { duracao, efeitoContado, ehNarracao, fraseNaoBaixou, mmssCurto, nomeDesfoque, nomeItem, plural } from './nomes'
import { BotoesNaoBaixou } from './paineis/NaoBaixou'
import { estaCerto, fraseDa, semBorrao, temSaida, useConferidas, useParadas } from './previa/alvo'
import type { Parada } from './previa/alvo'
import { marcarDeNovo } from './previa/marcarDeNovo'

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
      if ((render.rev ?? projeto.rev) < projeto.rev) avisarPronto('Vídeo pronto, sem o que você mudou depois.', () => setAberto(true), { rotulo: 'Ver', icone: Eye })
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

/** Quem está no celular baixa ali mesmo, do endereço em que o vídeo toca: um QR na própria tela não serve para nada. */
function BaixarNoCelular({ video, nome, className }: { video?: VideoPronto | null; nome: string; className?: string }) {
  const toast = useToast()
  const baixar = () => {
    if (!video?.url) { toast.info('Exemplo: o vídeo seria baixado agora.'); return }
    const a = document.createElement('a')
    a.href = video.url
    a.download = `${nome.replace(/[\\/:*?"<>|\p{Cc}]+/gu, ' ').trim() || 'video'}.mp4`
    document.body.appendChild(a); a.click(); a.remove()
    toast.info('Baixando. O vídeo fica em Downloads ou em Arquivos, no celular.')
  }
  return <Botao variante="primario" icone={Download} className={className} disabled={!video} onClick={baixar}>Baixar o vídeo</Botao>
}
/** No celular, Publicar vem depois: a página dele é feita para a tela do PC. */
const PublicarNoCelular = ({ id, deNovo, className }: { id: string; deNovo?: boolean; className?: string }) => {
  const nav = useNavigate()
  return <Botao icone={Send} className={className} onClick={() => nav(linkPublicar(id))}>{deNovo ? 'Publicar de novo' : 'Publicar'}<span className="ml-1.5 text-[12px] font-normal text-texto2">melhor no PC</span></Botao>
}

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
  // celular deitado: o vídeo encolhe, e os botões aparecem sem rolar
  const quadro = vertical === undefined ? 'mx-auto h-[min(58dvh,720px)] w-full [@media(max-height:500px)]:h-[46dvh]' : vertical ? 'mx-auto aspect-[9/16] h-[min(58dvh,720px)] w-auto [@media(max-height:500px)]:h-[46dvh]' : 'aspect-video w-full [@media(max-height:500px)]:mx-auto [@media(max-height:500px)]:h-[46dvh] [@media(max-height:500px)]:w-auto'
  return (
    <Modal aberto fechar={fechar} titulo={nome} largura={vertical ? 'max-w-[440px]' : 'max-w-4xl'}>
      {dados ? <div className="overflow-hidden rounded-xl bg-black"><Video src={dados.url} poster={dados.miniatura_url} controls autoPlay playsInline className={quadro} textoSem="Vídeo pronto" /></div>
        : carregando ? <Esqueleto className={quadro} />
          : <ErroCarregar compacto titulo="Não consegui abrir o vídeo" erro={erro ?? 'O arquivo do vídeo pronto não está mais no lugar. Gere de novo.'} tentar={recarregar} />}
      {antigo && <p className="mt-3 text-[13px] leading-5 text-texto2">Este vídeo é de antes das suas últimas mudanças.</p>}
      <div className="mt-4 flex flex-wrap justify-end gap-2">
        {toque() ? <>{dados && <BaixarNoCelular video={dados} nome={nome} className="!h-11 flex-1" />}<PublicarNoCelular id={id} className="!h-11 flex-1" /></> : <>
          {dados && <BotaoCelular lote={id} item={dados.item_id} titulo={nome} tam="md" className={alto} />}
          <Botao variante="primario" icone={Send} className={alto} onClick={() => nav(linkPublicar(id))}>Publicar</Botao>
        </>}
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
      {toque() ? <ProntoNoCelular deNovo={!!nova} assistir={assistir} /> : <div className="mt-4 flex flex-wrap justify-end gap-2">
        <Botao icone={Eye} className={alto} onClick={() => { fechar(); nav(linkVideo(id)) }}>Ver o vídeo</Botao>
        <Botao variante="primario" icone={Send} className={alto} onClick={() => nav(linkPublicar(id))}>{nova ? 'Publicar de novo' : 'Publicar'}</Botao>
      </div>}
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
function ProntoNoCelular({ deNovo, assistir }: { deNovo: boolean; assistir: () => void }) {
  const { projeto, id } = useEditor()
  const { dados, carregando } = useDados(() => apiDestaq.pronto(id), [id, projeto.rev_gerada])
  return (
    <div className="mt-4 flex flex-wrap gap-2">
      {(dados || carregando) && <BaixarNoCelular video={dados} nome={projeto.nome} className="!h-11 w-full" />}
      <Botao icone={Play} className="!h-11 flex-1" onClick={assistir}>Assistir</Botao>
      <PublicarNoCelular id={id} deNovo={deNovo} className="!h-11 flex-1" />
    </div>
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
  const pe = useRef<HTMLDivElement>(null), [temMais, descer] = useTemMais(pe)
  return (
    <>
      {!semVideo && !fechado && <Tempo previsao={previsao} semNoite={s === 'erro'} />}
      {s === 'erro' && !semVideo && !fechado && <p className="mt-2.5 text-[13px] leading-[18px] text-texto2"><span className="font-medium text-texto">Modo seguro:</span> usa só o processador e demora mais. Tudo o que você pôs continua no vídeo.</p>}
      <p className="mt-2.5 text-[12px] leading-4 text-texto2">{semVideo ? 'Não sobrou vídeo para gerar: devolva algum pedaço.' : fechado ? (ocupado ? 'O app está ocupado. Dá para gerar assim que as suas mudanças entrarem.' : 'O app está fechado. Abra pelo atalho Destaq para gerar.') : ENTRA_TUDO}</p>
      {/* o resumo rola por trás: gerar está sempre à vista, até no celular deitado */}
      <div ref={pe} data-rodape className={cx('sticky bottom-0 -mx-4 -mb-4 mt-3 flex flex-wrap justify-end border-t border-linha bg-painel px-4 py-3', s === 'erro' ? 'gap-1.5 [&>button]:px-3' : 'gap-2')}>
        {temMais && (
          <div className="pointer-events-none absolute inset-x-0 bottom-full flex h-14 items-end justify-center bg-gradient-to-t from-painel via-painel/85 to-transparent">
            <button type="button" data-mais onClick={descer} className={cx('pointer-events-auto flex items-end px-4 pb-1.5 text-[12px] font-medium text-texto', celular ? 'h-11' : 'h-8')}>
              <span className="inline-flex h-6 items-center gap-1 rounded-full border border-linha2 bg-painel3 px-2.5"><ChevronDown className="h-3.5 w-3.5 text-atencao" aria-hidden />Tem mais</span></button>
          </div>
        )}
        {/* deu erro: o outro jeito de tentar entra no lugar do "à noite", que erraria igual */}
        {s === 'erro' ? <Botao icone={ShieldCheck} className={cx(celular && '!h-11 flex-1')} disabled={semVideo || fechado || indo === 'agora'} carregando={indo === 'seguro'} onClick={() => void mandar(false, true)}>Gerar no modo seguro</Botao>
          : <Botao icone={Moon} className={cx(celular && '!h-11 flex-1')} disabled={semVideo || fechado || indo === 'agora'} carregando={indo === 'noite'} onClick={() => void mandar(true)}>Gerar à noite</Botao>}
        <Botao variante="primario" icone={s === 'erro' ? RotateCcw : Wand2} className={cx(celular && '!h-11 flex-1')} disabled={semVideo || fechado || indo === 'noite' || indo === 'seguro'} carregando={indo === 'agora'} onClick={() => void mandar(false)}>
          {s === 'erro' ? 'Tentar de novo' : s === 'antigo' ? 'Gerar de novo' : 'Gerar agora'}
        </Botao>
      </div>
    </>
  )
}

/** Ainda há resumo atrás do rodapé? E como chegar nele. */
function useTemMais(pe: RefObject<HTMLElement>): [boolean, () => void] {
  const [tem, setTem] = useState(false)
  useEffect(() => {
    const caixa = pe.current?.closest<HTMLElement>('[role="dialog"]')
    if (!caixa?.firstElementChild) return
    const olhar = () => setTem(caixa.scrollHeight - caixa.scrollTop - caixa.clientHeight > 8)
    olhar()
    caixa.addEventListener('scroll', olhar, { passive: true })
    const o = new ResizeObserver(olhar)
    o.observe(caixa); o.observe(caixa.firstElementChild)
    return () => { caixa.removeEventListener('scroll', olhar); o.disconnect() }
  }, [pe])
  return [tem, () => { const c = pe.current?.closest('[role="dialog"]'); c?.scrollBy({ top: Math.max(80, c.clientHeight - (pe.current?.offsetHeight ?? 0) - 72), behavior: 'smooth' }) }]
}

/** Como o vídeo vai sair e o que fica de fora. */
function Resumo({ fechar, avisos: doApp }: { fechar: () => void; avisos: string[] }) {
  const { projeto, preparo, edl, setAba, largura, conversa, abrirLinha, foco, setFoco, relogio } = useEditor()
  const { canalDe } = useCanais()
  const alto = largura === 'celular' ? '!h-11' : undefined
  const vertical = projeto.formato === 'vertical'
  const ouvindo = new Set(projeto.pedidos.filter((p) => p.estado === 'esperando').map((p) => p.n))
  const semResposta = new Set([...projeto.pedidos.filter((p) => p.estado === 'pendente').map((p) => p.n), ...projeto.pendencias.map((p) => p.n)].filter((n) => !ouvindo.has(n))).size
  const verNoChat = () => {
    // a primeira pergunta que ainda espera a pessoa
    const p = projeto.pendencias.find((x) => !ouvindo.has(x.n))
    const m = conversa.find((x) => x.pendencia === p?.id || x.resposta?.partes?.some((r) => r.pendencia === p?.id))
    if (largura !== 'pc') setAba('chat')
    abrirLinha(false)
    if (foco) setFoco(false)
    fechar()
    if (m) setTimeout(() => mostrarCartao(m.id), 60)
  }
  const baixando = projeto.itens.filter((i) => i.ligado && i.estado === 'esperando')
  const falharam = projeto.itens.filter((i) => i.ligado && i.estado === 'erro')
  // o que não baixou já está na lista, com os botões: o aviso do app sobre isso seria o mesmo recado duas vezes
  // o borrão sem o alvo também já está na lista, com o lugar e os botões
  const paradas = useParadas(projeto, edl), cortadas = oQueVai(projeto, edl, paradas, []).cortadas, comSaida = temSaida(projeto), comPerda = paradas.some((x) => x.motivo !== 'saiu')
  const avisos = doApp.filter((x) => !(falharam.length && /n[ãa]o (baix|veio|chegou)/i.test(x)) && !(comPerda && /perd(i|eu|eram) o alvo/i.test(x)) && !(comSaida && /sa(iu|[íi]ram) da imagem/i.test(x)))
  const usados = new Set(projeto.trechos.map((t) => t.video))
  const sumidos = projeto.videos.filter((v) => usados.has(v.id) && (v.sumiu || preparo[v.id]?.arquivo === 'sumiu'))
  const nomes = baixando.slice(0, 2).map((i) => `"${nomeItem(i)}"`).join(' e ') + (baixando.length > 2 ? ` e mais ${baixando.length - 2}` : '')
  const fora: { chave: string; texto: string; /** dois botões: descem para a linha de baixo quando não cabem */ larga?: boolean; acao?: ReactNode }[] = [
    ...sumidos.map((v) => ({ chave: v.id, texto: `O vídeo ${v.nome} mudou de lugar.`, acao: <BotaoReligar video={v} /> })),
    ...(semResposta ? [{ chave: 'pend', texto: semResposta === 1 ? '1 pedido espera a sua resposta no chat.' : `${semResposta} pedidos esperam a sua resposta no chat.`,
      acao: <Botao tam="sm" className={alto} onClick={verNoChat}>Ver no chat</Botao> }] : []),
    ...(ouvindo.size ? [{ chave: 'ouv', texto: ouvindo.size === 1 ? '1 pedido espera o app terminar de ouvir o vídeo.' : `${ouvindo.size} pedidos esperam o app terminar de ouvir o vídeo.` }] : []),
    ...cortadas.slice(0, 2).map((x) => ({ chave: x.chave, texto: `${x.nome} ${x.texto} estava num pedaço que você tirou.`, acao: <Botao tam="sm" className={alto} onClick={() => { relogio.pausar(); relogio.ir(x.em!); fechar() }}>Ver</Botao> })),
    ...(cortadas.length > 2 ? [{ chave: 'cortadas', texto: `E mais ${cortadas.length - 2} num pedaço que você tirou.` }] : []),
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
      {paradas.length > 0 && <OQueVai fechar={fechar} paradas={paradas} />}
      {fora.length + avisos.length > 0 && (
        <section className="mt-4">
          <h4 className="flex items-center gap-1.5 text-[13px] font-medium text-texto"><AlertTriangle className="h-4 w-4 text-atencao" aria-hidden />{fora.length ? 'O que não vai entrar' : 'Antes de gerar'}</h4>
          <ul className="mt-1.5 divide-y divide-linha">
            {avisos.map((x) => <li key={x} data-aviso className="flex min-h-10 items-center py-1.5 text-[13px] leading-[18px] text-texto2 [overflow-wrap:anywhere]">{x}</li>)}
            {fora.map((x) => <li key={x.chave} className={cx('flex min-h-10 items-center py-1.5', x.larga ? 'flex-wrap gap-x-1.5 gap-y-2' : 'gap-3')}><span className={cx('text-[13px] leading-[18px] text-texto2 [overflow-wrap:anywhere]', x.larga ? 'w-full' : 'min-w-0 flex-1')}>{x.texto}</span>{x.acao}</li>)}
          </ul>
        </section>
      )}
      {!paradas.length && <OQueVai fechar={fechar} paradas={paradas} />}
    </>
  )
}
interface Vai { chave: string; nome: string; texto: string; em?: number; /** onde a agulha para, se não é em `em` */ ir?: number; /** o texto não é cortado: desce para a linha de baixo */ inteiro?: boolean; conferido?: boolean }
/** Quantas linhas aparecem antes de "Ver mais": o resumo é para bater o olho. */
const CABEM = 6
/** O que entra no vídeo e em que momento, e o que a pessoa pôs num pedaço que depois saiu. */
function oQueVai(p: Projeto, edl: Edl, paradas: Parada[], conferidas: Parada[]): { textos: Vai[]; memes: Vai[]; efeitos: Vai[]; borroes: Vai[]; conferidos: Vai[]; musicas: Vai[]; saiu: Vai[]; legenda: Vai; cortadas: Vai[] } {
  const textos: Vai[] = [], memes: Vai[] = [], efeitos: (Vai & { conta: [string, string] })[] = [], borroes: Vai[] = [], musicas: Vai[] = [], cortadas: Vai[] = []
  for (const i of p.itens) {
    // baixando ou não baixou: está em "O que não vai entrar"
    if (!i.ligado || i.estado === 'esperando' || i.estado === 'erro') continue
    const texto = i.tipo === 'texto' ? `“${(i.texto ?? '').replace(/\s+/g, ' ')}”` : nomeItem(i), j = janelaFinal(edl, i)
    const x = { chave: i.id, nome: i.tipo === 'texto' ? 'Texto' : i.tipo !== 'midia' ? 'Efeito' : ehNarracao(i) ? 'Narração' : i.midia === 'som' ? 'Som' : 'Meme', texto }
    const la = j && { ...x, em: j[0], ir: j[0] + dentroDe(j) }
    if (la) { if (i.tipo === 'texto') textos.push(la); else if (i.tipo === 'midia') memes.push(la); else efeitos.push({ ...la, conta: efeitoContado(i) }) } else cortadas.push({ ...x, em: finalMaisPerto(edl, i.video, i.inicio) })
  }
  // borrão posto à mão; o que ficou sem o alvo já está no aviso, com o lugar e os botões, e o que a pessoa conferiu tem linha própria
  for (const d of p.desfoques) {
    const j = [...paradas, ...conferidas].some((x) => x.d.id === d.id) ? null : janelaFinal(edl, d)
    if (j) borroes.push({ chave: d.id, nome: 'Proteção', texto: nomeDesfoque(d), em: j[0], ir: j[0] + dentroDe(j) })
  }
  for (const m of p.musicas) {
    if (!m.ligado) continue
    const j = janelaFinal(edl, m), x = { chave: m.id, nome: 'Música', texto: m.nome || 'Música' }
    if (j) musicas.push({ ...x, em: j[0] }); else cortadas.push({ ...x, em: finalMaisPerto(edl, m.video ?? '', m.inicio ?? 0) })
  }
  // pedaço cortado e palavra riscada: colados, saem juntos
  const fora: { video: string; inicio: number; fim: number }[] = []
  for (const x of [...cortados(p, edl), ...p.riscos.filter((r) => r.ligado)].sort((a, b) => a.video.localeCompare(b.video) || a.inicio - b.inicio)) {
    const u = fora[fora.length - 1]
    if (u && u.video === x.video && x.inicio <= u.fim + 0.05) u.fim = Math.max(u.fim, x.fim); else fora.push({ video: x.video, inicio: x.inicio, fim: x.fim })
  }
  const ordem = (l: Vai[]) => l.sort((a, b) => a.em! - b.em!)
  return {
    textos: ordem(textos), memes: ordem(memes), efeitos: contarEfeitos(efeitos.sort((a, b) => a.em! - b.em!)), borroes: ordem(borroes), musicas: ordem(musicas), cortadas,
    conferidos: conferidas.map((x) => ({ chave: x.chave, nome: 'Proteção', texto: `${nomeDesfoque(x.d)}, até sair da imagem. Já conferido`, em: x.t, inteiro: true, conferido: true })),
    saiu: fora.length ? [{ chave: 'cortes', nome: 'Saiu', texto: `${plural(fora.length, 'pedaço', 'pedaços')}, ${duracao(fora.reduce((s, c) => s + c.fim - c.inicio, 0))}`, em: Math.min(...fora.map((c) => finalMaisPerto(edl, c.video, c.inicio))) }] : [],
    legenda: { chave: 'legenda', nome: 'Legenda', texto: p.regras.find((r) => r.chave === 'legenda.ligada')?.valor !== false ? 'ligada' : 'desligada' },
  }
}
/** Todos os efeitos numa linha, "3 zooms, 1 câmera lenta", que leva ao primeiro. `l` já vem na ordem do vídeo. O número não se separa do nome na quebra. */
function contarEfeitos(l: (Vai & { conta: [string, string] })[]): Vai[] {
  if (!l.length) return []
  const vezes = new Map<string, { n: number; conta: [string, string] }>()
  for (const { conta } of l) vezes.set(conta[0], { n: (vezes.get(conta[0])?.n ?? 0) + 1, conta })
  const { em, ir } = l[0]
  return [{ chave: 'efeitos', nome: l.length > 1 ? 'Efeitos' : 'Efeito', texto: [...vezes.values()].map(({ n, conta }) => plural(n, ...conta).replace(' ', '\u00a0')).join(', '), em, ir, inteiro: true }]
}
/** Tocar numa linha fecha a janela e leva ao lugar. */
function OQueVai({ fechar, paradas }: { fechar: () => void; paradas: Parada[] }) {
  const { projeto, edl, relogio, largura } = useEditor()
  const [tudo, setTudo] = useState(false)
  const conferidas = useConferidas(projeto, edl)
  const v = useMemo(() => oQueVai(projeto, edl, paradas, conferidas), [projeto, edl, paradas, conferidas])
  const grupos = [v.textos, v.memes, v.efeitos, v.borroes, v.musicas], total = grupos.reduce((n, g) => n + g.length, 0)
  // fechado: um de cada por vez, para cinquenta textos não esconderem a música
  let vagas = tudo ? total : Math.max(grupos.filter((g) => g.length).length, CABEM - 1 - v.saiu.length - v.conferidos.length)
  const quantos = grupos.map(() => 0)
  while (vagas > 0 && quantos.some((q, k) => q < grupos[k].length)) for (let k = 0; k < grupos.length && vagas > 0; k++) if (quantos[k] < grupos[k].length) { quantos[k]++; vagas-- }
  const linhas = [v.legenda, ...v.saiu, ...v.conferidos, ...grupos.flatMap((g, k) => g.slice(0, quantos[k]))], restam = total - quantos.reduce((a, b) => a + b)
  const alto = largura === 'celular' ? 'min-h-11' : 'min-h-8'
  return (
    <section className="mt-4" aria-label="O que vai no vídeo">
      <h4 className="text-[13px] font-medium text-texto">O que vai no vídeo</h4>
      {paradas.length > 0 && <ul aria-label="Fica sem borrão" className="mt-1.5 space-y-2">{paradas.map((x) => <SemBorrao key={x.chave} x={x} fechar={fechar} />)}</ul>}
      <ul className="mt-1">
        {linhas.map((x) => {
          const miolo = <><span className="w-[60px] shrink-0 text-texto2">{x.nome}</span><span className={cx('min-w-0 flex-1 text-texto', x.inteiro ? 'break-words py-1 leading-[18px]' : 'truncate')}>{x.texto}{x.conferido && <Check className="ml-1 inline h-3.5 w-3.5 align-[-2px] text-sucesso" aria-hidden />}</span>{x.em !== undefined && <span className="num shrink-0 text-texto2">{mmssCurto(x.em)}</span>}</>
          return <li key={x.chave}>{x.em === undefined ? <span className="flex min-h-8 items-center gap-2 text-[13px]">{miolo}</span>
            : <button type="button" title="Ir para este ponto" onClick={() => { relogio.pausar(); relogio.ir(x.ir ?? x.em!); fechar() }} className={cx('-mx-2 flex w-[calc(100%+16px)] items-center gap-2 rounded-lg px-2 text-left text-[13px] hover:bg-painel2', alto)}>{miolo}</button>}</li>
        })}
      </ul>
      {(restam > 0 || tudo) && total > 0 && <Botao tam="sm" variante="fantasma" aria-expanded={tudo} className={cx('mt-1', largura === 'celular' && '!h-11')} onClick={() => setTudo(!tudo)}>{tudo ? 'Ver menos' : `Ver mais ${restam}`}</Botao>}
    </section>
  )
}
/** Proteção que acaba no meio do vídeo: diz de onde em diante a placa ou o rosto aparece. Tocar na frase leva até lá. */
function SemBorrao({ x, fechar }: { x: Parada; fechar: () => void }) {
  const ed = useEditor(), dedo = ed.largura === 'celular' ? '!h-11' : undefined, saiu = x.motivo === 'saiu'
  const [frase, hora] = semBorrao(x)
  const ver = () => { ed.relogio.pausar(); fechar(); ed.abrirLinha(false); ed.escolher({ tipo: 'desfoque', id: x.d.id }); ed.irPara(x.d.video, x.s) }
  return (
    <li data-sem-borrao={x.motivo} className="rounded-xl border border-atencao/40 bg-atencao/10 px-3 py-2">
      <button type="button" title="Ir para este ponto" onClick={ver} className={cx('flex w-full items-center gap-2 rounded text-left text-[13px] leading-[18px] text-texto', dedo && 'min-h-11')}>
        <ShieldAlert className="h-4 w-4 shrink-0 self-start text-atencao [margin-top:1px]" aria-hidden />
        <span className="min-w-0"><b className="font-semibold">{frase}<span className="num">{hora}</span>.</b> {fraseDa(x).replace(' aqui', '')}</span></button>
      <div className="mt-1.5 flex flex-wrap gap-1.5">
        <Botao tam="sm" className={dedo} onClick={() => { fechar(); marcarDeNovo(ed, x.d, x) }}>Marcar de novo</Botao>
        {saiu && <Botao tam="sm" variante="fantasma" className={dedo} onClick={() => estaCerto(ed.id, x)}>Está certo</Botao>}
      </div>
    </li>
  )
}
const Dado = ({ nome, children }: { nome: string; children: ReactNode }) => (
  <div className="rounded-xl border border-linha bg-painel2/60 px-3 py-2 [@media(max-height:500px)]:py-1"><dt className="text-[12px] text-texto2 [@media(max-height:500px)]:sr-only">{nome}</dt><dd className="mt-0.5 flex [@media(max-height:500px)]:mt-0 items-center gap-1.5 text-[15px] font-semibold text-texto">{children}</dd></div>
)
