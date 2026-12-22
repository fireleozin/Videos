// As linhas da fala: título do vídeo, frase, pausa em etiqueta e pedaço cortado.
import { createContext, memo, useContext, useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore } from 'react'
import type { MutableRefObject, RefObject } from 'react'
import { flushSync } from 'react-dom'
import { FastForward, Mic, Pause, RotateCcw, Scissors, Undo2 } from 'lucide-react'
import { apiDestaq } from '../../../api/destaq'
import type { JeitoPausa, Preparo } from '../../../api/tiposDestaq'
import { useToast } from '../../../components/Toast'
import { Barra, Botao, Segmentado } from '../../../components/ui'
import type { Edl } from '../../../lib/destaq/edl.ts'
import { cx } from '../../../lib/formato'
import { useEditor } from '../editor'
import type { Editor } from '../editor'
import { duracao, mmssCurto } from '../nomes'
import { semFoco } from './comum'
import { pontoFinal } from './fala'
import type { Escolha, LinhaFala, ModeloFala, PalavraTela } from './fala'
import { Flutuante } from './Flutuante'

interface ValorFala {
  escolha: Escolha; modelo: ModeloFala; edl: Edl; celular: boolean; preparo: Preparo; muitos: boolean
  forcar: MutableRefObject<Map<number, () => void>>; mandar: Editor['mandar']; /** leva o vídeo a um instante da câmera ou da narração */ irPara: (quem: string, s: number) => void; marcar: () => void
}
export const CtxFala = createContext<ValorFala>(null!)
export const JEITOS: { valor: JeitoPausa; rotulo: string }[] = [{ valor: 'manter', rotulo: 'Deixar' }, { valor: 'acelerar', rotulo: 'Acelerar' }, { valor: 'cortar', rotulo: 'Cortar' }]

/** Um punhado de linhas: longe da vista vira um espaço vazio da mesma altura. */
export function Bloco({ n, linhas, raiz }: { n: number; linhas: LinhaFala[]; raiz: RefObject<HTMLDivElement> }) {
  const { forcar, edl, modelo, marcar } = useContext(CtxFala)
  const [perto, setPerto] = useState(n < 2)
  const el = useRef<HTMLDivElement>(null)
  const altura = useRef(0)
  useEffect(() => {
    const m = forcar.current
    m.set(n, () => { if (!el.current?.childElementCount) flushSync(() => setPerto(true)) })
    const o = new IntersectionObserver(([x]) => {
      if (!x.isIntersecting && el.current?.childElementCount) altura.current = el.current.offsetHeight
      setPerto(x.isIntersecting)
    }, { root: raiz.current, rootMargin: '600px 0px' })
    o.observe(el.current!)
    return () => { m.delete(n); o.disconnect() }
  }, [n, forcar, raiz])
  useLayoutEffect(() => { if (perto) marcar() }, [perto, marcar])
  const chute = linhas.reduce((s, l) => s + (l.tipo === 'frase' ? 26 + 24 * Math.ceil((l.ate - l.de + 1) / 6) : 60), 0)
  return (
    <div ref={el} style={perto ? undefined : { height: altura.current || chute }}>
      {perto && linhas.map((l) => l.tipo === 'frase'
        ? <Frase key={l.id} l={l} hora={mmssCurto(pontoFinal(modelo, edl, l.video, l.inicio))} palavras={modelo.palavras.slice(l.de, l.ate + 1)} />
        : l.tipo === 'video' ? <TituloVideo key={l.id} l={l} /> : l.tipo === 'narracao' ? <TituloNarracao key={l.id} l={l} /> : <Cortado key={l.id} l={l} />)}
    </div>
  )
}

function TituloNarracao({ l }: { l: Extract<LinhaFala, { tipo: 'narracao' }> }) {
  const recado = l.estado === 'vazio' || l.estado === 'ouvindo' ? 'Ouvindo a gravação. O texto aparece sozinho.'
    : l.estado === 'sem_fala' ? 'Não achei fala nesta gravação.'
      : l.estado === 'erro' ? 'Não consegui ouvir a sua narração, e ela pode ter um dado pessoal. Tente de novo ou tire a narração.'
      : l.toca ? 'Só para ler: clique numa palavra para ir até ela.' : 'Nada do que ela diz toca no vídeo. Mude o começo dela ou estique a ponta na linha do tempo.'
  return (
    <div data-narracao={l.item} className="mb-1 mt-3 px-1 first:mt-1">
      <h3 className="flex items-center gap-2 text-[13px] font-semibold tracking-normal text-texto"><Mic className="h-3.5 w-3.5 shrink-0 text-texto2" aria-hidden /><span className="shrink-0">Narração</span>{l.nome && <span className="truncate font-sans text-[12px] font-normal text-texto3" title={l.nome}>{l.nome}</span>}</h3>
      <p className="mt-1 text-[13px] leading-5 text-texto2">{recado}</p>
      {l.estado === 'erro' && <OuvirDeNovo video={l.item} />}
    </div>
  )
}

function TituloVideo({ l }: { l: Extract<LinhaFala, { tipo: 'video' }> }) {
  const { preparo, muitos, modelo } = useContext(CtxFala)
  const f = preparo[l.video]?.fala
  const comErro = f?.estado === 'erro' || (l.estado === 'erro' && !f)
  const recado = l.estado === 'sem_fala' ? 'Ninguém fala neste vídeo. Para mexer nele, pare no ponto certo e peça no chat com “aqui”.'
    : comErro ? `Não consegui ouvir o ${l.nome}. Dá para editar parando no ponto.`
      : f?.estado === 'fila' || l.estado === 'vazio' ? 'Ainda vou ouvir este vídeo.' : f?.estado === 'fazendo' ? `Ouvi até ${mmssCurto(f.ate_s ?? 0)}. O resto aparece sozinho.` : ''
  const nomear = muitos || modelo.narracoes.length > 0
  if (!nomear && !recado) return null
  return (
    <div className="mb-1 mt-3 px-1 first:mt-1">
      {nomear && <h3 className="flex items-baseline gap-2 text-[13px] font-semibold tracking-normal text-texto"><span className="shrink-0">{muitos ? `Vídeo ${l.n}` : 'Vídeo'}</span><span className="truncate font-sans text-[12px] font-normal text-texto3" title={l.nome}>{l.nome}</span></h3>}
      {recado && <p className="mt-1 text-[13px] leading-5 text-texto2 [overflow-wrap:anywhere]" role={comErro ? 'alert' : undefined}>{recado}</p>}
      {comErro && <OuvirDeNovo video={l.video} />}
    </div>
  )
}
/** Pede ao app para tentar ouvir outra vez o vídeo que deu erro. */
function OuvirDeNovo({ video }: { video: string }) {
  const { id, controle, largura } = useEditor()
  const toast = useToast()
  const [indo, setIndo] = useState(false)
  return <Botao tam="sm" icone={RotateCcw} carregando={indo} className={cx('mt-2', largura === 'celular' && '!h-11')} {...semFoco} onClick={async () => {
    setIndo(true)
    try { await apiDestaq.prepararDeNovo(id, video); await controle.consultar() } catch (e) { toast.erro(e) } finally { setIndo(false) }
  }}>Ouvir de novo</Botao>
}

const nomePalavra = (w: PalavraTela) => [w.texto || w.dito, w.risco && 'riscada', w.trocada && `corrigida, a fala é ${w.dito}`, w.escondida && 'sem legenda', w.muda && 'sem som'].filter(Boolean).join(', ')
const dica = (w: PalavraTela) => (w.risco ? 'Riscada: sai do vídeo. Clique para voltar' : w.trocada ? `Na fala: “${w.dito}”` : w.escondida ? 'Sem legenda aqui' : w.muda ? 'Sem som aqui' : undefined)

const Frase = memo(function Frase({ l, hora, palavras }: { l: Extract<LinhaFala, { tipo: 'frase' }>; hora: string; palavras: PalavraTela[] }) {
  const { escolha, irPara } = useContext(CtxFala)
  const marca = useSyncExternalStore(escolha.assinar, () => escolha.trecho(l.de, l.ate))
  const [sel, achados] = marca.split('/')
  const [a, b] = sel ? sel.split(':').map(Number) : [-1, -2]
  const lista = achados ? achados.split(',').map((x) => x.split('-').map(Number)) : []
  return (
    <div className="flex gap-1 py-0.5">
      <Botao variante="fantasma" tam="sm" className="num -mt-0.5 h-6 w-11 shrink-0 !border-transparent !px-0 text-[12px] font-normal text-texto3 hover:!border-linha2" title={`Ir para ${hora}`} aria-label={`Ir para ${hora}`} {...semFoco} onClick={() => irPara(l.video, l.inicio)}>{hora}</Botao>
      <p className="dc-frase min-w-0 flex-1 text-[14px] leading-[26px] text-texto">
        {palavras.map((w) => (
          <span key={w.k}>
            {!w.engolida && (
              <span role="button" tabIndex={-1} data-k={w.k} className="dc-palavra" aria-pressed={w.k >= a && w.k <= b} aria-label={nomePalavra(w)} title={dica(w)}
                data-riscada={w.risco ? '' : undefined} data-trocada={w.trocada && !w.risco ? '' : undefined} data-escondida={(w.escondida || w.muda) && !w.risco ? '' : undefined}
                data-achada={lista.some(([x, y]) => w.k >= x && w.k <= y) ? '' : undefined}>{w.texto}</span>
            )}{' '}
            {w.pausa && <Etiqueta w={w} />}{w.pausa && ' '}
          </span>
        ))}
      </p>
    </div>
  )
}, (x, y) => x.l.sinal === y.l.sinal && x.l.de === y.l.de && x.l.id === y.l.id && x.hora === y.hora && x.palavras[0].risco === y.palavras[0].risco)

const ICONE_PAUSA = { manter: Pause, acelerar: FastForward, cortar: Scissors }
const DITO_PAUSA = { manter: 'pausa', acelerar: 'acelerada', cortar: 'cortada' }
/** "pausa 1,8 s": um toque abre Deixar, Acelerar, Cortar. */
function Etiqueta({ w }: { w: PalavraTela }) {
  const { mandar, celular } = useContext(CtxFala)
  const [aberta, setAberta] = useState(false)
  const ref = useRef<HTMLButtonElement>(null)
  const p = w.pausa!, Icone = ICONE_PAUSA[p.jeito]
  return (
    <span ref={ref as RefObject<HTMLSpanElement>} className="inline-block align-middle">
      <Botao tam="sm" variante="fantasma" aria-haspopup="dialog" aria-expanded={aberta} title="Mudar só esta pausa" {...semFoco} onClick={() => setAberta(!aberta)}
        className={cx('num h-6 !gap-1 !rounded-full !px-2 text-[12px] font-normal', p.jeito === 'cortar' && 'line-through decoration-erro', p.jeito !== 'manter' && '!text-texto3')}>
        <Icone className="h-3 w-3" aria-hidden />{DITO_PAUSA[p.jeito]} {duracao(p.fim - p.inicio)}
      </Botao>
      {aberta && (
        <Flutuante ancora={ref} fechar={() => setAberta(false)} rotulo="Esta pausa" folha={celular} largura={270}>
          <div className="p-3">
            <p className="mb-2 text-[13px] text-texto2">Só esta pausa, de {duracao(p.fim - p.inicio)}:</p>
            <Segmentado className="w-full" opcoes={JEITOS} valor={p.jeito} mudar={(j) => { mandar([{ op: 'pausa.mudar', video: p.video, inicio: p.inicio, fim: p.fim, jeito: j }]); setAberta(false) }} />
          </div>
        </Flutuante>
      )}
    </span>
  )
}

function Cortado({ l }: { l: Extract<LinhaFala, { tipo: 'cortado' }> }) {
  const { mandar } = useContext(CtxFala)
  return (
    <div className="my-1.5 rounded-[10px] border border-dashed border-linha2 bg-fundo/50 px-2.5 py-1.5">
      <div className="flex items-center gap-2">
        <Scissors className="h-3.5 w-3.5 shrink-0 text-texto3" aria-hidden />
        <span className="num min-w-0 flex-1 text-[13px] text-texto2">Cortado: {duracao(l.fim - l.inicio)}</span>
        <Botao tam="sm" icone={Undo2} {...semFoco} onClick={() => mandar([{ op: 'trecho.devolver', video: l.video, inicio: l.inicio, fim: l.fim }])}>Devolver</Botao>
      </div>
      {l.texto && <p className="mb-0.5 mt-1 line-clamp-3 text-[13px] leading-5 text-texto3 line-through decoration-texto3/60">{l.texto}</p>}
    </div>
  )
}

/** "Ouvindo o vídeo 2 de 3", com a barra. */
export function Ouvindo({ n, de, feito }: { n: number; de: number; feito: number }) {
  return (
    <div className="px-3 pb-2.5">
      <p className="mb-1.5 flex justify-between gap-2 text-[13px] text-texto2"><span role="status">{de > 1 ? `Ouvindo o vídeo ${n} de ${de}` : 'Ouvindo o vídeo'}</span><span className="num">{Math.round(feito * 100)}%</span></p>
      <Barra valor={feito} className="h-1" />
    </div>
  )
}
