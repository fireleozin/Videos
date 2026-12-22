import { SeloHdr, usaHdr } from '../../components/SeloHdr'
import { memo, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import {
  AlertTriangle, ChevronDown, Film, Scissors, ShieldAlert, ShieldCheck, Split, CircleCheck, CircleSlash, Clock, EyeOff, Loader2, Maximize2, Play, RefreshCw, Replace, SlidersHorizontal, Sparkles,
  Timer, Wrench,
} from 'lucide-react'
import type { Corte, Enquadramento, VideoLote } from '../../api/types'
import { urlMiniatura } from '../../api/client'
import { MusicaDoCorte, SeloMusicaCorte } from '../../components/Musica'
import { Botao, HoraPlacar, Interruptor, NotaPalavra, Selecao, Selo, corNota } from '../../components/ui'
import { Miniatura } from '../../components/Midia'
import { useHorarios } from '../../lib/contexto'
import { cx, mmss, mmss2 } from '../../lib/formato'
import { useFora } from '../../lib/hooks'
import { placasDoCorte, resumoPlacas } from '../../lib/placas'
import type { PadraoPlacas } from '../../lib/placas'
import { EditorCorte } from './editor/EditorCorte'
import type { AbaEditor } from './editor/EditorCorte'
import { contarEfeitos, resumoEditor } from './editor/tempoCorte'
import { temPainelAuto } from './automacao'
import type { PadroesAuto } from './automacao'
import { PainelOQueFez, ResumoAutomacao, TEXTO_SELOS_DESLIGADOS } from './OQueOAppFez'
import { AjustesExtras, SeloPergunta, SeloValores } from './Revisao141'
import { SeloMarcado } from '../../components/CartaoCorteCompacto'
import { avisoPrevia } from './modoSeguro'

export const MODOS: { id: Enquadramento; nome: string }[] = [
  { id: 'auto', nome: 'Automático (segue os rostos)' },
  { id: 'rosto', nome: 'Rosto (recorte seguindo o rosto)' },
  { id: 'duplo', nome: 'Duas pessoas (empilhado)' },
  { id: 'cinema', nome: 'Vídeo inteiro com fundo desfocado' },
]

const VEREDITO = {
  aprovar: { cor: 'verde' as const, texto: 'Revisor aprovou', icone: CircleCheck },
  ajustar: { cor: 'amarelo' as const, texto: 'Revisor ajustou', icone: Wrench },
  rejeitar: { cor: 'vermelho' as const, texto: 'Revisor sugere descartar', icone: CircleSlash },
}

/** As 4 notas, com nomes que um leigo entende. */
const NOTAS: [string, keyof Pick<Corte, 'nota_gancho' | 'nota_arco' | 'nota_emocao' | 'nota_autonomia'>, string][] = [
  ['Gancho', 'nota_gancho', 'Prende nos primeiros segundos'],
  ['Começo, meio e fim', 'nota_arco', 'A história fecha dentro do corte'],
  ['Emoção', 'nota_emocao', 'Risada, susto, tensão ou surpresa'],
  ['Entende sem contexto', 'nota_autonomia', 'Quem nunca viu o canal entende'],
]

/** Aviso do cartão: uma frase e, quando dá, um botão que resolve. */
function AvisoCorte({ texto, acao, titulo, extra }: { texto: string; acao?: { rotulo: string; fazer: () => void }; titulo?: string; extra?: React.ReactNode }) {
  return (
    <div className="flex items-center gap-2 rounded-lg border border-atencao/25 bg-atencao/[0.06] py-1 pl-2.5 pr-1 text-[13px] leading-5" title={titulo}>
      <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-atencao" />
      <span className="min-w-0 flex-1 text-texto">{texto}</span>
      {acao && <Botao tam="sm" variante="fantasma" className="text-texto underline-offset-2 hover:underline" onClick={(e) => { e.stopPropagation(); acao.fazer() }}>{acao.rotulo}</Botao>}
      {extra}
    </div>
  )
}

/** Abre DENTRO do cartão (empurra o conteúdo para baixo), sem cobrir nada.
 *  Tempo e imagem (trechos, efeitos, desfoque) moram no editor: aqui fica só um resumo com o atalho. */
function MaisAjustes({ c, mudar, abrirEditor, placas }: { c: Corte; mudar: (fn: (c: Corte) => void) => void; abrirEditor: (aba: AbaEditor) => void; placas?: PadraoPlacas }) {
  const dur = c.trechos.reduce((s, t) => s + Math.max(0, t.fim - t.inicio), 0)
  const ef = contarEfeitos(c)
  const areas = (c.desfoques ?? []).filter((d) => d.ligado !== false).length
  const comPlacas = placasDoCorte(c, placas)
  const linhas: { aba: AbaEditor; nome: string; valor: string }[] = [
    { aba: 'tempo', nome: 'Tempo', valor: `${c.trechos.length} ${c.trechos.length === 1 ? 'trecho' : 'trechos'} · ${mmss(dur)}` },
    { aba: 'legenda', nome: 'Legenda', valor: c.legenda_trocas?.length ? `${c.legenda_trocas.length} ${c.legenda_trocas.length === 1 ? 'frase trocada' : 'frases trocadas'}` : 'como o app ouviu' },
    { aba: 'efeitos', nome: 'Efeitos', valor: ef ? `${ef} ${ef === 1 ? 'efeito' : 'efeitos'}` : 'nenhum' },
    { aba: 'desfoque', nome: 'Desfoque', valor: [c.desfocar && 'rostos', comPlacas ? 'placas' : resumoPlacas(c, placas), areas && `${areas} ${areas === 1 ? 'área' : 'áreas'}`].filter(Boolean).join(' · ') || (comPlacas === undefined ? 'placas: como no canal' : 'nada desfocado') },
  ]
  return (
    <div id={`ajustes-${c.id}`} className="mt-3 animate-entra rounded-xl border border-linha bg-painel2/40 p-4">
      <div className="grid grid-cols-1 gap-x-6 gap-y-3 2xl:grid-cols-[minmax(0,260px)_minmax(0,1fr)]">
        <div>
          <label className="rotulo" htmlFor={`modo-${c.id}`}>Enquadramento</label>
          <Selecao id={`modo-${c.id}`} value={c.modo} onChange={(e) => mudar((x) => { x.modo = e.target.value as Enquadramento })}>
            {MODOS.map((m) => <option key={m.id} value={m.id}>{m.nome}</option>)}
          </Selecao>
          <div className="mt-1">
            <Interruptor compacto ligado={c.tirar_pausas} mudar={(v) => mudar((x) => { x.tirar_pausas = v })} rotulo="Tirar pausas"
              descricao="Cortes secos nos silêncios; risadas e reações ficam." />
          </div>
          <MusicaDoCorte id={c.id} valor={c.musica} mudar={(m) => mudar((x) => { x.musica = m })} />
        </div>
        <div className="min-w-0">
          <span className="text-[13px] font-medium text-texto2">No editor</span>
          <ul className="mt-1.5 divide-y divide-linha rounded-lg border border-linha">
            {linhas.map((l) => (
              <li key={l.aba} className="flex min-h-10 items-center gap-3 px-3 py-1.5">
                <span className="w-[72px] shrink-0 text-[13px] text-texto2">{l.nome}</span>
                <span className="num min-w-0 flex-1 truncate text-[13px] text-texto">{l.valor}</span>
                <Botao tam="sm" variante="fantasma" icone={Film} className="text-primario-claro hover:text-primario-claro" onClick={() => abrirEditor(l.aba)}
                  title={`Abre o editor na parte de ${l.nome.toLowerCase()}`}>Abrir no editor</Botao>
              </li>
            ))}
          </ul>
        </div>
      </div>
      <p className="mt-2 text-[12px] leading-[18px] text-texto3">Mudou o enquadramento ou a música? Clique em “Atualizar prévia” para ver como ficou.</p>
    </div>
  )
}

/** Quebra o gancho em linhas como na tela (caixa de título ≈ 20 letras por linha no 9:16). */
const LETRAS_POR_LINHA = 20
function linhasNaTela(t: string): number {
  const palavras = t.trim().split(/\s+/).filter(Boolean)
  if (!palavras.length) return 0
  let linhas = 1
  let atual = 0
  for (const p of palavras) {
    const n = atual ? atual + 1 + p.length : p.length
    if (n > LETRAS_POR_LINHA && atual) { linhas++; atual = p.length } else atual = n
  }
  return linhas
}

function CampoGancho({ id, valor, mudar }: { id: string; valor: string; mudar: (v: string) => void }) {
  const ref = useRef<HTMLTextAreaElement>(null)
  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${el.scrollHeight + 2}px`
  }, [valor])
  const linhas = linhasNaTela(valor)
  const cortado = /(…|\.\.\.|,)\s*$/.test(valor.trim())
  return (
    <div onClick={(e) => e.stopPropagation()}>
      <div className="flex items-baseline justify-between gap-2">
        <label className="rotulo mb-1" htmlFor={id}>Gancho na tela</label>
        <span className={cx('flex items-center gap-1', linhas > 2 ? 'text-[13px] font-medium text-atencao' : 'text-[12px] text-texto3')}
          title="A caixa amarela no topo do vídeo mostra umas 20 letras por linha. Até 2 linhas lê-se num relance.">
          {linhas > 2 && <AlertTriangle className="h-3 w-3 shrink-0" />}
          {linhas <= 2 ? `cabe em ${linhas || 1} ${linhas === 2 ? 'linhas' : 'linha'}` : `${linhas} linhas na tela · encurte`}
        </span>
      </div>
      <textarea ref={ref} id={id} rows={1} value={valor} onChange={(e) => mudar(e.target.value.replace(/\n/g, ' '))}
        className="campo resize-none overflow-hidden py-2 text-[16px] font-semibold leading-6" />
      {cortado && (
        <p className="mt-1 flex items-center gap-1.5 text-[13px] font-medium text-atencao">
          <AlertTriangle className="h-3 w-3 shrink-0" />O gancho termina no meio da frase. Complete ou corte numa palavra forte.
        </p>
      )}
    </div>
  )
}

/** Corte forte: nota 60 ou mais e o revisor não sugere descartar. O mesmo critério com ou sem IA (sem IA não há revisor). */
export const ehForte = (c: Corte) => c.forca >= 60 && c.critica?.veredito !== 'rejeitar'

/** Primeira frase do motivo, curta o bastante para caber no cartão. */
export function motivoCurto(t: string, max = 110) {
  const s = t.trim().replace(/\.$/, '')
  if (s.length <= max) return s
  const corte = s.slice(0, max)
  return `${corte.slice(0, Math.max(corte.lastIndexOf(' '), max - 20)).replace(/[,;:]$/, '')}…`
}

/** Como a interface chama um corte: pelo horário de postagem (o id interno não diz nada à usuária). */
export const rotuloCorte = (c: Corte, n: number) => c.horario || `Corte ${n}`

export const TEXTO_CONSENTIMENTO = 'Envolve a vida de outra pessoa (salário etc.): só use com autorização dela.'

/** Avisos do motor em palavras simples (os que a tela conhece; o resto aparece como veio). */
export function avisoSimples(t: string): string {
  if (/fala-chave/i.test(t) && /não é literal/i.test(t)) return 'O Claude citou uma frase um pouco diferente do que foi dito; confira o trecho.'
  if (/fala-chave/i.test(t) && /fora dos trechos/i.test(t)) return 'A frase que o Claude citou fica fora do corte; confira o começo e o fim.'
  if (/fala-chave/i.test(t) && /não existe/i.test(t)) return 'O Claude citou uma frase que não está no vídeo, por isso este corte ficou de fora.'
  if (/lista do que esconder.*não foi refeita/i.test(t)) return 'Você mudou o trecho, mas falta a transcrição de um vídeo: o app não refez os bipes. Confira o corte antes de gerar.'
  if (/^Rebaixado para a reserva: /i.test(t)) return t.replace(/^Rebaixado para a reserva: /i, 'Foi para as reservas: ')
  if (/sem ninguém na câmera/i.test(t)) return 'Começa sem ninguém na câmera (só a paisagem ou objetos nos primeiros segundos).'
  return t
}

/** Aviso ligado à "Parte 1/2" (a outra parte fora do lote, ou fora de ordem), com o jeito de resolver. */
export interface AvisoParte { texto: string; acao?: { rotulo: string; fazer: () => void } }
/** Tira do motivo o começo "Precisa de autorização: …" (a tela já mostra o aviso próprio). */
export const motivoSemConsentimento = (m: string) => m.replace(/^Precisa de autorização:.*?\)\.\s*/, '')

const PADROES_DESLIGADOS: PadroesAuto = { memes: false, comentarios: false }

export const CartaoCorte = memo(function CartaoCorte({
  c, numero, loteId, videos, selecionado, longoMin, aoSelecionar, mudar, aoPrevia, aoAssistir, semOriginais, trocarPor, aoTrocar, conflitoHorario, mudouDesdePrevia,
  padroes = PADROES_DESLIGADOS, versao2, aoOuvir, avisarDesfazer, aoCorrigir, aoLiberarNome, aoDesfazerNome, semMemesAprovados, avisosParte, placas, motorista = false,
}: {
  c: Corte
  numero: number
  loteId: string
  videos: VideoLote[]
  selecionado: boolean
  longoMin: number
  aoSelecionar: () => void
  mudar: (fn: (c: Corte) => void) => void
  aoPrevia: () => void
  /** Toca a prévia grande no player da esquerda. */
  aoAssistir: () => void
  /** Os originais foram apagados pela limpeza: sem prévias novas. */
  semOriginais?: boolean
  /** Só nas reservas: os cortes marcados que ela pode substituir. */
  trocarPor?: { id: string; rotulo: string }[]
  aoTrocar?: (id: string) => void
  conflitoHorario: boolean
  mudouDesdePrevia: boolean
  /** 1.4.0: padrões do lote para meme e comentário automáticos */
  padroes?: PadroesAuto
  /** plano da 1.4.0 (tem o painel "O que o app fez") */
  versao2?: boolean
  /** toca um momento do vídeo original no player da esquerda */
  aoOuvir?: (video: string, inicio: number, fim: number) => void
  avisarDesfazer?: (texto: string, desfazer: () => void) => void
  aoCorrigir?: (errada: string, certa: string) => Promise<boolean>
  aoLiberarNome?: (nome: string) => Promise<boolean>
  aoDesfazerNome?: (nome: string) => void
  semMemesAprovados?: boolean
  /** a outra parte da história fora do lote ou marcada antes desta */
  avisosParte?: AvisoParte[]
  /** o que vale para as placas neste lote (a escolha do Estúdio vence a do canal) */
  placas?: PadraoPlacas
  /** 1.7.2: canal do lote é Motorista de app (textos de passageiro/cena encenada) */
  motorista?: boolean
}) {
  const horarios = useHorarios()
  const [fez, setFez] = useState(false)
  const mostraFez = !!aoOuvir && !!avisarDesfazer && temPainelAuto(c, !!versao2)
  const [ajustes, setAjustes] = useState(false)
  /** 1.6: editor do corte aberto (em qual aba) */
  const [editor, setEditor] = useState<AbaEditor | null>(null)
  const [todosSelos, setTodosSelos] = useState(false)
  const [todosAvisos, setTodosAvisos] = useState(false)
  const resumoEd = resumoEditor(c, placas)
  const [detalhes, setDetalhes] = useState(false)
  const [descAberta, setDescAberta] = useState(false)
  const [trocando, setTrocando] = useState(false)
  const [posMenu, setPosMenu] = useState<{ left: number; top?: number; bottom?: number } | null>(null)
  useEffect(() => {
    if (!trocando) return
    const fechar = () => setTrocando(false)
    window.addEventListener('scroll', fechar, true)
    window.addEventListener('resize', fechar)
    return () => { window.removeEventListener('scroll', fechar, true); window.removeEventListener('resize', fechar) }
  }, [trocando])
  const refTroca = useFora<HTMLDivElement>(trocando, () => setTrocando(false))
  const refAjustes = useRef<HTMLDivElement>(null)
  const t0 = c.trechos[0]
  const tN = c.trechos[c.trechos.length - 1]
  const poster = t0 ? (urlMiniatura(loteId, t0.video, t0.inicio + 1) ?? videos.find((v) => v.id === t0.video)?.miniatura_url) : null
  const longoCurto = c.alerta_longo ?? (c.longo && c.duracao_estimada < longoMin)
  const ehLongo = c.longo && !longoCurto
  const cr = c.critica ? VEREDITO[c.critica.veredito] : null
  const ganchos = [...new Set([c.titulo_gancho, ...c.ganchos_alternativos])].filter(Boolean)
  const notas = NOTAS.map(([r, k]) => `${r} ${c[k]}`).join(' · ')
  // avisos viram frases com ação (o que fazer), não etiquetas soltas
  const avisos: { chave: string; texto: string; acao?: { rotulo: string; fazer: () => void }; titulo?: string }[] = []
  // 1.6.3: a prévia travou (ou deu erro) neste PC: a montagem pode travar também. Fica em primeiro, à vista.
  const prev = avisoPrevia(c)
  if (prev) avisos.push({ chave: 'previa', texto: prev.texto, titulo: prev.titulo })
  if (longoCurto) avisos.push({
    chave: 'longo', texto: `Tem ${mmss(c.duracao_estimada)}; precisa de ${mmss(longoMin)} para monetizar no TikTok.`,
    titulo: 'Conta depois de tirar as pausas. Aumente o fim do trecho (sem encher linguiça) ou use outro corte longo.',
    acao: { rotulo: 'Aumentar o fim', fazer: () => setEditor('tempo') },
  })
  // o motivo do revisor fica à vista no cartão (antes só em Detalhes), marcado ou não
  if (c.critica?.veredito === 'rejeitar') {
    const motivo = c.critica.problemas[0] ? motivoCurto(c.critica.problemas[0]) : ''
    avisos.push({
      chave: 'revisor', texto: `O revisor sugere descartar${motivo ? `: ${motivo}` : ''}${motivo.endsWith('…') ? '' : '.'}`,
      titulo: c.critica.problemas.join('\n') || undefined,
      acao: c.aprovado && !trocarPor ? { rotulo: 'Não usar', fazer: () => mudar((x) => { x.aprovado = false }) } : undefined,
    })
  }
  if (conflitoHorario) avisos.push({ chave: 'horario', texto: `Outro corte também está às ${c.horario}. Escolha outro horário abaixo.` })
  // corte feito à mão ("Meus trechos"): o mesmo piso de 14 s líquidos dos outros
  if (c.manual && c.duracao_estimada < 14) avisos.push({
    chave: 'curto', texto: `Tem ${Math.round(c.duracao_estimada)} s sem as pausas: curto demais (mínimo 14 s).`,
    acao: { rotulo: 'Aumentar', fazer: () => setEditor('tempo') },
  })

  // os outros avisos (motor, partes, selos desligados) entram na mesma lista, depois dos que têm ação
  const linhasAviso = [
    ...avisos,
    ...(avisosParte ?? []).map((a) => ({ chave: `parte-${a.texto}`, texto: a.texto, acao: a.acao, titulo: undefined as string | undefined })),
    // os avisos de "Parte 1/2" do motor são refeitos aqui na hora (avisosParte), então não repetem
    ...(c.avisos ?? []).filter((p) => !/outra parte desta história|Parte 2 está marcada para antes/i.test(p))
      .map((p) => ({ chave: `m-${p}`, texto: avisoSimples(p), acao: undefined, titulo: undefined as string | undefined })),
    ...(!!c.selos?.length && !c.selos_ligado && c.aviso_selos ? [{
      chave: 'selos', texto: TEXTO_SELOS_DESLIGADOS, titulo: undefined as string | undefined,
      acao: mostraFez ? { rotulo: 'Ver os selos', fazer: () => setFez(true) } : undefined,
    }] : []),
  ]
  // selos secundários: o primeiro à vista, o resto atrás do "+N"
  const temMusica = !!c.musica && c.musica.modo !== 'lote'
  const selosExtras: { chave: string; nome: string; no: React.ReactNode }[] = [
    ...(resumoEd ? [{ chave: 'ed', nome: resumoEd, no: <button type="button" onClick={(e) => { e.stopPropagation(); setEditor(contarEfeitos(c) ? 'efeitos' : 'desfoque') }} className="rounded-full" title="Abrir o editor"><Selo icone={Film}>{resumoEd}</Selo></button> }] : []),
    ...(c.pergunta_resultado ? [{ chave: 'perg', nome: 'Pergunta do resultado', no: <SeloPergunta c={c} motorista={motorista} /> }] : []),
    ...(c.manual ? [{ chave: 'mao', nome: 'Feito à mão', no: <Selo icone={Scissors} titulo="Corte feito à mão em “Meus trechos”">Feito à mão</Selo> }] : []),
    ...(c.desfocar ? [{ chave: 'desf', nome: 'Com desfoque', no: <Selo icone={EyeOff} titulo="Os rostos das outras pessoas saem desfocados neste corte">Com desfoque</Selo> }] : []),
    ...(temMusica ? [{ chave: 'mus', nome: 'Música do corte', no: <SeloMusicaCorte valor={c.musica} /> }] : []),
    ...(usaHdr(videos, c.trechos.map((t) => t.video)) ? [{ chave: 'hdr', nome: 'Cor do celular corrigida (HDR)', no: <SeloHdr /> }] : []),
    ...(c.trechos.length > 1 ? [{ chave: 'tr', nome: `${c.trechos.length} trechos`, no: <span className="whitespace-nowrap text-[12px] text-texto3">{c.trechos.length} trechos</span> }] : []),
  ]

  const resumoAjustes = `${MODOS.find((m) => m.id === c.modo)?.nome.split(' (')[0]}${c.tirar_pausas ? ' · sem pausas' : ''}`
  const parar = (e: React.SyntheticEvent) => e.stopPropagation()
  // detalhes e mais ajustes: abrem dentro do cartão, embaixo, empurrando o resto ("O que o app fez" é a linha da varinha)
  const linhaBotoes = (
      <div className="mt-1.5 flex items-center gap-2" onClick={parar}>
        <button type="button" onClick={() => setDetalhes((d) => !d)} aria-expanded={detalhes} aria-controls={`detalhes-${c.id}`}
          title={`Notas${ganchos.length > 1 ? `, ${ganchos.length - 1} ${ganchos.length - 1 === 1 ? 'outro gancho' : 'outros ganchos'}` : ''} e motivo`}
          className="-ml-1.5 flex h-8 min-w-0 flex-1 items-center gap-1.5 rounded-lg px-1.5 text-left text-[13px] text-texto2 hover:bg-painel2 hover:text-texto">
          <ChevronDown className={cx('h-4 w-4 shrink-0 transition-transform', detalhes && 'rotate-180')} />Detalhes
          <span className="whitespace-nowrap text-texto3 max-[1535px]:hidden">· notas{ganchos.length > 1 ? ', ganchos' : ''} e motivo</span>
        </button>
        <Botao tam="sm" variante={resumoEd ? 'suave' : 'secundario'} icone={Film} onClick={() => setEditor('efeitos')}
          title={`Editor: efeitos com linha do tempo, início e fim arrastando, desfoque${resumoEd ? ` (${resumoEd})` : ''}`}>
          Editar
        </Botao>
        <Botao tam="sm" variante={ajustes ? 'suave' : 'secundario'} icone={SlidersHorizontal} onClick={() => setAjustes((a) => !a)}
          aria-expanded={ajustes} aria-controls={`ajustes-${c.id}`} title={resumoAjustes}>
          Mais ajustes<ChevronDown className={cx('h-3.5 w-3.5 transition-transform', ajustes && 'rotate-180')} />
        </Botao>
      </div>
  )

  return (
    <article aria-label={`Corte ${numero}${c.horario ? `, ${c.horario}` : ""}`}
      onClick={aoSelecionar}
      className={cx('relative rounded-card border bg-painel p-3.5 transition-colors',
        selecionado ? 'border-white/35 shadow-[0_0_0_1px_#ffffff22]' : 'border-linha hover:border-linha2')}
    >
      <div className="flex gap-3.5">
        {/* prévia 9:16 (fora do lote: só a imagem fica apagada; o texto continua legível) */}
        <div className="relative w-[120px] shrink-0">
          <button type="button" onClick={(e) => { e.stopPropagation(); aoAssistir() }}
            title={c.previa_url ? 'Assistir a prévia grande' : 'Ainda sem prévia: clique em “Atualizar prévia”'}
            aria-label={c.previa_url ? 'Assistir a prévia grande' : 'Sem prévia ainda'}
            className={cx('group/prev relative block aspect-[9/16] w-full overflow-hidden rounded-xl border border-linha bg-black transition-opacity', !c.aprovado && 'opacity-50')}>
            {c.previa_url && c.previa_estado !== 'gerando'
              ? <video src={`${c.previa_url}#t=0.8`} poster={poster ?? undefined} preload="metadata" muted playsInline className="h-full w-full object-cover" />
              : <Miniatura src={poster} vertical className="h-full w-full opacity-80" />}
            {c.previa_url && c.previa_estado !== 'gerando' && (
              <span className="absolute inset-0 flex items-center justify-center bg-black/10 transition-colors group-hover/prev:bg-black/35">
                <span className="flex h-10 w-10 items-center justify-center rounded-full bg-white/90 text-black shadow-lg transition-transform group-hover/prev:scale-110">
                  <Play className="ml-0.5 h-5 w-5" fill="currentColor" />
                </span>
              </span>
            )}
            {c.previa_url && c.previa_estado !== 'gerando' && (
              <span className={cx('pointer-events-none absolute left-1.5 flex items-center gap-1 rounded bg-black/70 px-1.5 text-[12px] leading-[18px] text-white opacity-0 transition-opacity group-hover/prev:opacity-100', ehLongo ? 'top-8' : 'top-1.5')}>
                <Maximize2 className="h-3 w-3" />Ver grande
              </span>
            )}
            {!c.previa_url && c.previa_estado !== 'gerando' && (
              <span className="pointer-events-none absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/85 to-transparent px-2 pb-2 pt-6 text-center text-[12px] text-white">
                {c.previa_estado === 'erro' ? 'A prévia falhou' : 'Sem prévia ainda'}
              </span>
            )}
            {c.previa_estado === 'gerando' && (
              <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 bg-black/70 text-[12px] text-white">
                <Loader2 className="h-5 w-5 animate-spin text-primario-claro" />Gerando prévia…
              </div>
            )}
            {ehLongo && (
              <span className="pointer-events-none absolute left-1.5 top-1.5 flex items-center gap-1 rounded bg-black/80 px-1.5 text-[12px] font-medium leading-[18px] text-[#7CE3A8]" title="Passa de 1 minuto (monetização do TikTok)">
                <Timer className="h-3 w-3" />mais de 1 min
              </span>
            )}
            {c.previa_url && <span className="num pointer-events-none absolute bottom-1.5 right-1.5 rounded bg-black/75 px-1.5 text-[12px] font-medium leading-[18px] text-white">{mmss(c.duracao_estimada)}</span>}
          </button>
          <Botao tam="sm" variante={mudouDesdePrevia ? 'suave' : 'fantasma'} icone={RefreshCw} className="mt-1.5 w-full px-1.5" disabled={c.previa_estado === 'gerando' || semOriginais}
            onClick={(e) => { e.stopPropagation(); aoPrevia() }} title={semOriginais ? 'Os vídeos originais deste lote já foram apagados para liberar espaço.' : 'Gera de novo com os tempos e o enquadramento atuais (uns 15 s)'}>
            Atualizar prévia
          </Botao>
          {c.relatorio_render?.aviso_previa && (
            <p className="mt-1 text-[12px] leading-4 text-texto3">{c.relatorio_render.aviso_previa}.</p>
          )}
        </div>

        {/* conteúdo */}
        <div className="min-w-0 flex-1">
          <div className="flex items-start gap-3">
            <div className="flex min-w-0 flex-1 flex-wrap items-center gap-x-2 gap-y-1 text-[13px]">
              {trocarPor && aoTrocar ? (
                <div ref={refTroca} className="relative" onClick={parar}>
                  <Botao tam="sm" variante="secundario" icone={Replace} aria-expanded={trocando}
                    onClick={(e) => {
                      // o menu vai para o <body> (acima do rodapé fixo) e abre para cima quando falta espaço embaixo
                      const r = e.currentTarget.getBoundingClientRect()
                      const alturaMenu = 60 + (trocarPor?.length ?? 1) * 38
                      const baixo = window.innerHeight - r.bottom
                      setPosMenu(baixo < alturaMenu + 90 ? { left: r.left, bottom: window.innerHeight - r.top + 6 } : { left: r.left, top: r.bottom + 6 })
                      setTrocando((t) => !t)
                    }}>Usar no lugar de um corte…</Botao>
                  {trocando && posMenu && createPortal(
                    <div className="fixed z-[55] w-[320px] animate-entra rounded-xl border border-linha2 bg-painel p-1.5 shadow-flutua" role="menu"
                      style={posMenu} onMouseDown={(e) => e.nativeEvent.stopPropagation()}>
                      <div className="px-2.5 pb-1.5 pt-1 text-[12px] text-texto3">Trocar por esta reserva:</div>
                      {trocarPor.length === 0 && <div className="px-2.5 py-2 text-[13px] text-texto3">Nenhum corte marcado para postar.</div>}
                      {trocarPor.map((o) => (
                        <button key={o.id} type="button" role="menuitem" onClick={() => { setTrocando(false); aoTrocar(o.id) }}
                          className="block w-full truncate rounded-lg px-2.5 py-2 text-left text-[13px] text-texto hover:bg-painel2">{o.rotulo}</button>
                      ))}
                    </div>, document.body,
                  )}
                </div>
              ) : (
                <label className={cx('flex h-8 cursor-pointer items-center gap-2 whitespace-nowrap pr-1 text-[14px] font-medium', c.aprovado ? 'text-texto' : 'text-texto2')}
                  onClick={parar}
                  title={c.aprovado ? 'Este corte vira vídeo ao clicar em “Gerar”. Desligue para deixar de fora.' : 'Fica de fora. Ligue para incluir.'}>
                  <Interruptor ligado={c.aprovado} ariaLabel={`Usar este corte (${rotuloCorte(c, numero)})`} mudar={(v) => mudar((x) => { x.aprovado = v })} />
                  {c.aprovado ? 'Usar este corte' : 'Fora do lote'}
                </label>
              )}
            </div>
            {/* horário do corte em "placar" (estilo Rolo); muda no seletor de horário mais abaixo */}
            {c.horario && !c.reserva && !c.sugestao && (
              <HoraPlacar hora={c.horario} className={cx('mt-0.5 shrink-0 text-[26px]', conflitoHorario ? 'text-atencao' : c.aprovado ? 'text-texto' : 'text-texto3')} />
            )}
            <NotaPalavra nota={c.forca} className="shrink-0" titulo={`Nota geral do revisor (serve para ordenar, não garante visualizações). ${notas}`} />
          </div>
          <div className="mt-0.5 flex flex-wrap items-center gap-x-2 text-[13px]">
            <button type="button" className="num -ml-1 flex h-8 items-center gap-1 whitespace-nowrap rounded-md px-1 text-texto2 hover:bg-painel2 hover:text-texto" title="Ir para este trecho no vídeo original"
              onClick={(e) => { e.stopPropagation(); aoSelecionar() }}>
              <Play className="h-3 w-3" />{t0 ? `${videos.length > 1 ? `Vídeo ${videos.findIndex((v) => v.id === t0.video) + 1} · ` : ''}${mmss2(t0.inicio)}–${mmss2(tN.fim)}` : '—'}
            </button>
            {cr && <Selo cor={cr.cor} icone={cr.icone} titulo={c.critica?.problemas.join('\n') || undefined}>{cr.texto}</Selo>}
            {c.parte && <Selo cor="violeta" icone={Split} titulo={`A mesma história continua em outro corte, postado em seguida. O vídeo mostra “PARTE ${c.parte.n}” no começo.`}>Parte {c.parte.n}/{c.parte.de}</Selo>}
            {c.marcado_pelo_criador && <SeloMarcado m={c.marcado_pelo_criador} />}
            {!c.sugestao && <SeloValores loteId={loteId} c={c} mudar={mudar} />}
            {(todosSelos ? selosExtras : selosExtras.slice(0, 1)).map((x) => <span key={x.chave} className="contents">{x.no}</span>)}
            {selosExtras.length > 1 && (
              <button type="button" onClick={(e) => { e.stopPropagation(); setTodosSelos((v) => !v) }} aria-expanded={todosSelos}
                className="h-[22px] rounded-md px-1.5 text-[12px] font-medium text-texto2 hover:bg-painel2 hover:text-texto"
                title={todosSelos ? 'Mostrar menos' : selosExtras.slice(1).map((x) => x.nome).join(', ')}>
                {todosSelos ? 'menos' : `+${selosExtras.length - 1}`}
              </button>
            )}
          </div>
          {c.exige_consentimento && (c.consentimento_confirmado ? (
            <p className="mt-1.5 flex items-start gap-1.5 text-[12px] leading-[18px] text-texto2">
              <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sucesso" aria-hidden />Autorizado: você confirmou que a pessoa deixou usar.
            </p>
          ) : (
            <p className="mt-1.5 flex items-start gap-1.5 rounded-lg border border-atencao/25 bg-atencao/[0.06] px-2.5 py-1.5 text-[13px] leading-5 text-texto">
              <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-atencao" aria-hidden />{TEXTO_CONSENTIMENTO}
            </p>
          ))}
          {/* avisos (curto para monetizar, revisor, horário, partes, citação aproximada…): o primeiro à vista, o resto em "+N" */}
          {linhasAviso.length > 0 && (
            <div className="mt-1.5" onClick={parar}>
              {linhasAviso.slice(0, 1).map((a) => <AvisoCorte key={a.chave} texto={a.texto} acao={a.acao} titulo={a.titulo}
                extra={linhasAviso.length > 1 && (
                  <button type="button" onClick={() => setTodosAvisos((v) => !v)} aria-expanded={todosAvisos}
                    className="h-7 shrink-0 whitespace-nowrap rounded-md px-1.5 text-[12px] font-medium text-texto2 hover:bg-atencao/10 hover:text-texto">
                    {todosAvisos ? 'menos' : `+${linhasAviso.length - 1} ${linhasAviso.length - 1 === 1 ? 'aviso' : 'avisos'}`}
                  </button>
                )} />)}
              {linhasAviso.length > 1 && (
                <>
                  {todosAvisos && (
                    <ul className="mt-1 space-y-0.5" aria-label="Outros avisos do corte">
                      {linhasAviso.slice(1).map((a) => (
                        <li key={a.chave} className="flex gap-1.5 text-[12px] leading-[18px] text-texto2" title={a.titulo}>
                          <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0 text-atencao" aria-hidden />
                          <span>{a.texto}{a.acao && <button type="button" className="ml-1 font-medium text-texto underline-offset-2 hover:underline"
                            onClick={() => a.acao!.fazer()}>{a.acao.rotulo}</button>}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                </>
              )}
            </div>
          )}
          {mostraFez && <ResumoAutomacao c={c} padroes={padroes} aberto={fez}
            abrir={() => { const abrir = !fez; setFez(abrir); if (abrir) setTimeout(() => refAjustes.current?.querySelector(`#fez-${CSS.escape(c.id)}`)?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }), 80) }} />}

          {/* gancho */}
          <div className="mt-2">
            <CampoGancho id={`gancho-${c.id}`} valor={c.titulo_gancho} mudar={(v) => mudar((x) => { x.titulo_gancho = v })} />
          </div>

          {/* descrição e horário */}
          <div className="mt-2.5 grid grid-cols-[minmax(0,1fr)_144px] gap-2.5" onClick={parar}>
            {!descAberta ? (
              <button type="button" aria-expanded={false} onClick={() => setDescAberta(true)} title="Ver e mudar a descrição do post" className="group/desc min-w-0 rounded-lg text-left">
                <span className="rotulo mb-1 block">Descrição do post <span className="font-normal text-texto3 group-hover/desc:text-texto">· mudar</span></span>
                <span className="line-clamp-2 text-[13px] leading-5 text-texto2">{c.descricao || 'Sem descrição ainda'}</span>
              </button>
            ) : <div>
              <label className="rotulo mb-1" htmlFor={`desc-${c.id}`}>Descrição do post</label>
              <button type="button" onClick={() => setDescAberta(false)} className="float-right rounded px-1 text-[12px] text-texto3 hover:text-texto">recolher</button>
              <textarea id={`desc-${c.id}`} autoFocus onFocus={(e) => e.target.setSelectionRange(e.target.value.length, e.target.value.length)} rows={3} value={c.descricao} placeholder="Escreva a descrição do post" onChange={(e) => { const v = e.target.value; mudar((x) => { x.descricao = v }) }}
                className="campo min-h-[76px] max-h-[136px] resize-y py-1.5 text-[13px] leading-5 [field-sizing:content]" />
            </div>}
            <div>
              <label className="rotulo mb-1" htmlFor={`hor-${c.id}`}>Horário</label>
              <Selecao id={`hor-${c.id}`} value={c.horario ?? ''} onChange={(e) => mudar((x) => { x.horario = e.target.value })}>
                {!c.horario && <option value="">Sem horário</option>}
                {[...new Set([...horarios, c.horario])].filter(Boolean).map((h) => <option key={h} value={h}>{h}</option>)}
              </Selecao>
              {conflitoHorario && <p className="mt-1 flex items-center gap-1 text-[13px] font-medium text-atencao"><Clock className="h-3.5 w-3.5" />Repetido</p>}
            </div>
          </div>

          {linhaBotoes}
        </div>
      </div>

      <div ref={refAjustes} onClick={parar}>
        {detalhes && (
          <div id={`detalhes-${c.id}`} className="mt-3 animate-entra rounded-xl border border-linha bg-painel2/30 p-3.5">
            <div className="mb-3 grid grid-cols-2 gap-x-5 gap-y-2.5" aria-label={`Notas: ${notas}`}>
              {NOTAS.map(([r, k, dica]) => (
                <div key={k} title={`${dica}: ${c[k]} de 100`}>
                  <div className="flex items-baseline justify-between gap-2 text-[13px] leading-5"><span className="truncate text-texto2">{r}</span><span className="num font-medium text-texto">{c[k]}</span></div>
                  <span className="mt-1 block h-1.5 w-full overflow-hidden rounded-full bg-painel3"><span className="block h-full rounded-full" style={{ width: `${c[k]}%`, background: corNota(c[k]) }} /></span>
                </div>
              ))}
            </div>
            {ganchos.length > 1 && (
              <div>
                <span className="mb-1 block text-[13px] text-texto2">Trocar o gancho por:</span>
                <div className="flex flex-wrap gap-1.5">
                {ganchos.filter((g) => g !== c.titulo_gancho).slice(0, 3).map((g) => (
                  <button key={g} type="button" title="Usar este gancho no lugar do atual"
                    onClick={() => mudar((x) => { x.ganchos_alternativos = [x.titulo_gancho, ...x.ganchos_alternativos.filter((a) => a !== g && a !== x.titulo_gancho)]; x.titulo_gancho = g })}
                    className="flex h-8 max-w-full items-center gap-1.5 truncate rounded-lg border border-dashed border-linha2 px-2.5 text-[13px] text-texto2 hover:border-primario-borda hover:bg-primario-fundo hover:text-texto">
                    <RefreshCw className="h-3.5 w-3.5 shrink-0" /><span className="truncate">{g}</span>
                  </button>
                ))}
                </div>
              </div>
            )}
            <div className={ganchos.length > 1 ? 'mt-3' : ''}>
              <span className="mb-1 block text-[13px] text-texto2">Por que foi escolhido:</span>
              <div className="flex flex-wrap gap-1.5">
                {c.etiquetas.map((e) => <Selo key={e} icone={Sparkles}>{e}</Selo>)}
              </div>
            </div>
            {c.motivo && <p className="mt-2 text-[13px] leading-5 text-texto2">{c.motivo}</p>}
            {!!c.ajustes_inicio?.length && (
              <p className="mt-2 text-[13px] leading-5 text-texto2"><span className="text-texto3">Começo ajustado: </span>{c.ajustes_inicio.join(' · ')}</p>
            )}
            {c.fala_chave && (
              <p className="mt-2 text-[13px] leading-5 text-texto2"><span className="text-texto3">Fala principal: </span>“{c.fala_chave}”
                {c.fala_chave_ok === false && <span className="ml-1 text-atencao">(não achei essa fala no vídeo)</span>}
                {c.fala_chave_ok === 'aproximada' && <span className="ml-1 text-texto3">(no vídeo está um pouco diferente)</span>}</p>
            )}

            {!!c.critica?.problemas.length && (
              <ul className="mt-1.5 space-y-0.5">
                {c.critica.problemas.map((p) => <li key={p} className="flex gap-1.5 text-[13px] leading-5 text-texto2"><AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-atencao" />{p}</li>)}
              </ul>
            )}
          </div>
        )}
        {fez && mostraFez && <PainelOQueFez c={c} padroes={padroes} mudar={mudar} aoOuvir={aoOuvir!} avisarDesfazer={avisarDesfazer!} aoCorrigir={aoCorrigir}
          aoLiberarNome={aoLiberarNome} aoDesfazerNome={aoDesfazerNome} semMemesAprovados={semMemesAprovados} aoAbrirEditor={() => setEditor('efeitos')} />}
        {ajustes && <MaisAjustes c={c} mudar={mudar} abrirEditor={setEditor} placas={placas} />}
        {editor && <EditorCorte aberto fechar={() => setEditor(null)} aba={editor} c={c} rotulo={rotuloCorte(c, numero)} loteId={loteId}
          videos={videos} mudar={mudar} aoPrevia={aoPrevia} semOriginais={semOriginais} placas={placas} motorista={motorista} />}
        {ajustes && <AjustesExtras c={c} mudar={mudar} motorista={motorista} />}
      </div>
    </article>
  )
})
