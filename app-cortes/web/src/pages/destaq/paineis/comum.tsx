// Peças dos painéis Fala, Ajustar e Colocar: envio com espera, campos de tempo, cores e "pôr e já escolher".
import { useCallback, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { Check, Minus, Pipette, Plus } from 'lucide-react'
import { api } from '../../../api/client'
import type { Op } from '../../../api/tiposDestaq'
import type { AparenciaLegenda } from '../../../api/types'
import { BotaoIcone, Deslizante } from '../../../components/ui'
import { cx, lerTempo } from '../../../lib/formato'
import { setasRadio } from '../../../lib/teclado'
import type { Editor } from '../editor'
import { recuar } from '../linha/tempo'
import { TEXTO_EM_CIMA, semCobrir } from './lugarTexto'
import { ehNarracao, mmssd } from '../nomes'
import './paineis.css'

/** O botão não tira o foco de onde ele está (atalhos do editor continuam valendo). */
export const semFoco = { onMouseDown: (e: React.MouseEvent) => e.preventDefault() }

/** Mudanças seguidas (deslizante, setas, digitação) ganham o mesmo nome: um desfazer só. */
export function useGrupo(base: string) {
  const g = useRef({ n: 0, quando: 0 })
  return useCallback(() => {
    const agora = Date.now()
    if (agora - g.current.quando > 1200) g.current.n = agora
    g.current.quando = agora
    return `${base}-${g.current.n}`
  }, [base])
}

/** Chama já e depois no máximo a cada `ms`; o último valor sempre sai, até ao desmontar. */
export function useLento<T>(f: (v: T) => void, ms = 120) {
  const ref = useRef(f)
  ref.current = f
  const e = useRef<{ t?: ReturnType<typeof setTimeout>; tem: boolean; v?: T }>({ tem: false })
  const soltar = useCallback(() => {
    const x = e.current
    clearTimeout(x.t); x.t = undefined
    if (x.tem) { x.tem = false; ref.current(x.v as T) }
  }, [])
  useEffect(() => soltar, [soltar])
  return useCallback((v: T) => {
    const x = e.current
    if (x.t !== undefined) { x.tem = true; x.v = v; return }
    ref.current(v)
    const volta = () => { x.t = undefined; if (x.tem) { x.tem = false; ref.current(x.v as T); x.t = setTimeout(volta, ms) } }
    x.t = setTimeout(volta, ms)
  }, [ms])
}

export function DeslizanteOp({ valor, mudar, ...p }: { valor: number; mudar: (v: number) => void; min: number; max: number; passo?: number; rotulo: string; mostrar?: (v: number) => string; sufixo?: string }) {
  const [local, setLocal] = useState<number | null>(null)
  const volta = useRef<ReturnType<typeof setTimeout>>()
  const enviar = useLento(mudar)
  useEffect(() => () => clearTimeout(volta.current), [])
  const v = local ?? valor
  return (
    <Deslizante {...p} valor={Math.min(p.max, Math.max(p.min, v))} mostrar={p.mostrar?.(v)}
      mudar={(x) => { setLocal(x); enviar(x); clearTimeout(volta.current); volta.current = setTimeout(() => setLocal(null), 800) }} />
  )
}

/** Um rótulo e o controle. `lado`: na mesma linha. */
export function Linha({ rotulo, children, lado, ajuda }: { rotulo: string; children: ReactNode; lado?: boolean; ajuda?: ReactNode }) {
  return (
    <div role="group" aria-label={rotulo}>
      <div className={cx(lado && 'flex min-h-8 items-center justify-between gap-3')}>
        <span className={cx('block text-[13px] text-texto2', !lado && 'mb-1.5')}>{rotulo}</span>
        {children}
      </div>
      {ajuda && <p className="mt-1 text-[12px] leading-[18px] text-texto3">{ajuda}</p>}
    </div>
  )
}
export function Secao({ titulo, children, acao }: { titulo?: string; children: ReactNode; acao?: ReactNode }) {
  return (
    <section className="space-y-3 border-t border-linha px-3 py-3 first:border-t-0">
      {titulo && <div className="flex min-h-7 items-center justify-between gap-2"><h3 className="text-[13px] font-semibold tracking-normal text-texto">{titulo}</h3>{acao}</div>}
      {children}
    </section>
  )
}

/** Botão de − ou +: um toque dá um passo, segurar repete. */
function BotaoPasso({ d, rotulo, dar }: { d: number; rotulo: string; dar: (d: number) => void }) {
  const t = useRef<ReturnType<typeof setTimeout>>()
  const ref = useRef(dar)
  ref.current = dar
  const parar = () => clearTimeout(t.current)
  useEffect(() => parar, [])
  return (
    <BotaoIcone icone={d < 0 ? Minus : Plus} rotulo={rotulo} className="border border-linha/70 bg-painel2 dc-quadrado"
      onPointerDown={(e) => {
        if (e.button) return
        e.preventDefault()
        ref.current(d)
        const de_novo = () => { ref.current(d); t.current = setTimeout(de_novo, 90) }
        t.current = setTimeout(de_novo, 450)
      }}
      onPointerUp={parar} onPointerLeave={parar} onPointerCancel={parar}
      onClick={(e) => { if (e.detail === 0) ref.current(d) }} />
  )
}

/** − [tempo] +. `relogio` mostra 1:23,4; senão, segundos ("2,5 s"). Enter ou sair do campo guarda; Esc desiste. */
export function CampoTempo({ rotulo, valor, passo = 0.1, mudar, dar, relogio, min = 0 }:
  { rotulo: string; valor: number; passo?: number; mudar: (v: number) => void; dar: (d: number) => void; relogio?: boolean; min?: number }) {
  const [texto, setTexto] = useState<string | null>(null)
  const mostrado = relogio ? mmssd(valor) : `${(Math.round(valor * 10) / 10).toFixed(1).replace('.', ',')} s`
  const guardar = () => {
    if (texto === null) return
    const v = lerTempo(texto.replace(/\s*s$/i, ''))
    setTexto(null)
    if (v !== null && v >= min && Math.abs(v - valor) > 0.049) mudar(v)
  }
  // sai da tela com o campo aberto: não perde o que foi digitado
  const ultimo = useRef(guardar)
  ultimo.current = guardar
  useEffect(() => () => ultimo.current(), [])
  return (
    <Linha rotulo={rotulo} lado>
      <span className="flex items-center gap-1">
        <BotaoPasso d={-passo} rotulo={`${rotulo}: menos`} dar={dar} />
        <input inputMode="decimal" aria-label={`${rotulo}, em ${relogio ? 'minutos e segundos' : 'segundos'}`} value={texto ?? mostrado}
          onFocus={(e) => { setTexto(mostrado); const x = e.target; setTimeout(() => x.select(), 0) }} onChange={(e) => setTexto(e.target.value)} onBlur={guardar}
          onKeyDown={(e) => {
            if (e.key === 'Enter') { guardar(); e.currentTarget.blur() }
            if (e.key === 'Escape') { e.stopPropagation(); setTexto(null); const x = e.currentTarget; setTimeout(() => x.blur(), 0) }
            if (e.key === 'ArrowUp' || e.key === 'ArrowDown') { e.preventDefault(); setTexto(null); dar(e.key === 'ArrowUp' ? passo : -passo) }
          }}
          className="campo num h-8 w-[84px] px-1 py-0 text-center text-[13px]" />
        <BotaoPasso d={passo} rotulo={`${rotulo}: mais`} dar={dar} />
      </span>
    </Linha>
  )
}

export const AMOSTRAS: { cor: string; nome: string }[] = [
  { cor: '#FFFFFF', nome: 'Branco' }, { cor: '#FFD84D', nome: 'Amarelo' }, { cor: '#3EE58A', nome: 'Verde' }, { cor: '#FF5C5C', nome: 'Vermelho' }, { cor: '#5EADF7', nome: 'Azul' },
]
const rgb = (c: string) => [1, 3, 5].map((k) => parseInt(c.slice(k, k + 2), 16))
const distancia = (a: string, b: string) => { const x = rgb(a), y = rgb(b); return Math.hypot(x[0] - y[0], x[1] - y[1], x[2] - y[2]) }
/** Amostras de cor, a do canal e "outra cor". `padrao`: nome da opção "sem cor própria" (valor null). */
export function Cores({ rotulo, valor, mudar, doCanal, padrao }: { rotulo: string; valor: string | null; mudar: (c: string | null) => void; doCanal?: string; padrao?: string }) {
  const igual = (a: string | null, b: string | null) => (a ?? '').toUpperCase() === (b ?? '').toUpperCase()
  // quase igual a uma das fixas (o amarelo): fica só a do canal, no lugar dela
  const parecida = doCanal ? AMOSTRAS.find((x) => distancia(x.cor, doCanal) < 70) : undefined
  const lista: { cor: string | null; nome: string }[] = [
    ...(padrao ? [{ cor: null, nome: padrao }] : []), ...AMOSTRAS.map((x) => (x === parecida ? { cor: doCanal!.toUpperCase(), nome: `${x.nome}, cor do canal` } : x)),
    ...(doCanal && !parecida ? [{ cor: doCanal.toUpperCase(), nome: 'Cor do canal' }] : []),
  ]
  const livre = valor !== null && !lista.some((x) => igual(x.cor, valor))
  const mandar = useLento(mudar, 200)
  return (
    <Linha rotulo={rotulo}>
      <div className="flex flex-wrap items-center gap-0.5">
        <div role="radiogroup" aria-label={rotulo} className="flex flex-wrap items-center gap-0.5">
          {lista.map((x) => {
            const sim = igual(x.cor, valor)
            return (
              <button key={x.nome} type="button" role="radio" aria-checked={sim} aria-label={x.nome} title={x.nome} tabIndex={sim || (livre && x === lista[0]) ? 0 : -1}
                onClick={() => mudar(x.cor)} onKeyDown={(e) => setasRadio(e, lista.map((y) => y.cor), x.cor, mudar)}
                className="dc-quadrado flex h-8 w-8 items-center justify-center rounded-lg hover:bg-painel3">
                <span className={cx('flex h-6 w-6 items-center justify-center rounded-full border', sim ? 'border-texto shadow-[0_0_0_2px_rgb(var(--painel)),0_0_0_4px_rgb(var(--primario-borda))]' : 'border-linha2')}
                  style={x.cor ? { background: x.cor } : undefined}>
                  {x.cor === null ? <span className="text-[12px] font-bold text-texto2">A</span> : sim ? <Check className="h-3.5 w-3.5 text-black" strokeWidth={3} /> : null}
                </span>
              </button>
            )
          })}
        </div>
        <label className="dc-quadrado relative flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg focus-within:outline focus-within:outline-2 focus-within:outline-foco hover:bg-painel3" title="Outra cor">
          <span className={cx('flex h-6 w-6 items-center justify-center rounded-full border', livre ? 'border-texto shadow-[0_0_0_2px_rgb(var(--painel)),0_0_0_4px_rgb(var(--primario-borda))]' : 'border-contorno')} style={livre ? { background: valor! } : undefined}>
            <Pipette className={cx('h-3.5 w-3.5', livre ? 'text-black' : 'text-texto2')} aria-hidden />
          </span>
          <input type="color" value={valor ?? '#FFFFFF'} onChange={(e) => mandar(e.target.value.toUpperCase())} aria-label={`${rotulo}: outra cor`} className="absolute inset-0 h-full w-full cursor-pointer opacity-0" />
        </label>
      </div>
    </Linha>
  )
}

// ------------------------------------------------------------------ o jeito do canal (cor, tamanho e estilo de fábrica da legenda)
const guardadas = new Map<string, Promise<AparenciaLegenda>>()
export const LEGENDA_PADRAO: AparenciaLegenda = { fonte: 'Inter Black', cor: '#FFFFFF', cor_destaque: '#FFC72C', tamanho_pct: 100, contorno: true, pos_y_pct: 70, max_palavras: 3, estilo: 'padrao' }
export function useLegendaDoCanal(canal: string): AparenciaLegenda {
  const [l, setL] = useState(LEGENDA_PADRAO)
  useEffect(() => {
    let vivo = true
    if (!guardadas.has(canal)) {
      const p = api.aparencia(canal || undefined).then((a) => ({ ...LEGENDA_PADRAO, ...a.legenda, estilo: a.legenda.estilo || 'padrao' }))
      guardadas.set(canal, p)
      p.catch(() => guardadas.delete(canal))
    }
    guardadas.get(canal)!.then((x) => { if (vivo) setL(x) }).catch(() => { /* sem resposta: fica o padrão */ })
    return () => { vivo = false }
  }, [canal])
  return l
}

// ------------------------------------------------------------------ pôr na agulha
/** Ponto da agulha, já parada. null quando o vídeo todo foi cortado. */
export function naAgulha(ed: Editor) {
  const a = ed.agulha()
  ed.relogio.pausar()
  return a && { video: a.video, inicio: Math.round(a.s * 1000) / 1000 }
}
/** O id do texto que acabou de entrar: o campo dele abre já com o foco. */
export const paraEscrever: { id: string | null } = { id: null }
/** Um som comprido não recua tudo: basta sobrar um pedaço que se perceba. */
export const BASTA = 5
/** No fim do vídeo (é onde ele para) ou de um pedaço, o que entra recua para aparecer inteiro. */
export function comEspaco(ed: Pick<Editor, 'edl' | 'projeto'>, op: Op): { op: Op; em: number | null } {
  const x = op as { video?: string; inicio?: number; fim?: number; trecho?: string; id?: string; tipo?: string }
  const copiado = op.op === 'item.copiar' ? ed.projeto.itens.find((i) => i.id === x.id) : null
  const solto = copiado ? !copiado.inteiro && !ehNarracao(copiado) : /^(texto|midia|efeito)\.inserir$/.test(op.op) && x.tipo !== 'transicao' && !op.inteiro && !op.papel
  const dur = copiado ? copiado.fim - copiado.inicio : (x.fim ?? 0) - (x.inicio ?? 0)
  if (!solto || x.video === undefined || x.inicio === undefined || dur <= 0) return { op, em: null }
  const a = recuar(ed.edl, { video: x.video, inicio: x.inicio, trecho: x.trecho }, Math.min(dur, BASTA))
  if (!a) return { op, em: null }
  const lugar = { video: a.video, inicio: a.inicio, ...(a.trecho ? { trecho: a.trecho } : {}) }
  return { op: { ...op, ...lugar, ...(copiado ? {} : { fim: dur > BASTA ? a.inicio + dur : a.fim }) } as Op, em: a.a }
}
/** Manda a mudança que cria alguma coisa e já deixa essa coisa escolhida. */
export function porEEscolher(ed: Editor, pedida: Op) {
  const x = comEspaco(ed, pedida), em = x.em, { op, cheio } = semCobrir(ed, x.op)
  const tipo = op.op.startsWith('musica') ? 'musica' as const : op.op.startsWith('trecho') ? 'trecho' as const : 'item' as const
  const lista = () => { const p = ed.controle.ler().projeto!; return (tipo === 'musica' ? p.musicas : tipo === 'trecho' ? p.trechos : p.itens) as { id: string }[] }
  const antes = new Set(lista().map((x) => x.id))
  ed.mandar([op])
  const novo = lista().find((x) => !antes.has(x.id))
  if (!novo) return null
  if (em !== null && !ed.relogio.tocando) ed.relogio.ir(em + 0.3)
  if (op.op === 'texto.inserir') { paraEscrever.id = novo.id; ed.abrirLinha(false) }      // no celular, o campo fica no lugar da linha do tempo
  ed.escolher({ tipo, id: novo.id })
  if (cheio) window.dispatchEvent(new Event(TEXTO_EM_CIMA))
  return novo.id
}

/** Pede à prévia uma tarefa feita em cima do vídeo (mover a imagem, escolher o ponto do zoom). No celular ela precisa aparecer. */
export function abrirNaPrevia(ed: Editor, evento: 'destaq:mover-imagem' | 'destaq:mirar-zoom', detail: { tipo: 'item' | 'trecho'; id: string }) {
  ed.relogio.pausar()
  ed.abrirLinha(false)
  setTimeout(() => window.dispatchEvent(new CustomEvent(evento, { detail })), 0)
}
