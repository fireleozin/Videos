import { useEffect, useRef, useState } from 'react'
import { Loader2, Mic, Square, X } from 'lucide-react'
import { MOCK, enviarArquivo } from '../api/client'
import { cx } from '../lib/formato'

const MAX_S = 60
/** passou disto escrevendo o que ouviu: a pessoa escolhe entre esperar e digitar */
const DEMORA_MS = 15000
/** a primeira vez carrega o que o app usa para ouvir: demora mais, e a tela diz o que está fazendo */
const PRIMEIRA_MS = 2500
let jaOuviu = false
export interface Demora { esperar: () => void; escrever: () => void }
/** a pessoa está com o dedo na tela: não é "clique", nem "este PC" */
export const toque = () => window.matchMedia('(pointer: coarse)').matches
/** O que deu errado ao abrir o microfone, em português de gente. */
function porQueNaoAbriu(e: unknown): string {
  const nome = (e as DOMException)?.name
  if (nome === 'NotFoundError' || nome === 'OverconstrainedError') return toque() ? 'Não achei o microfone deste celular. Dá para escrever o pedido aqui.' : 'Não achei um microfone neste PC.'
  if (nome === 'NotReadableError' || nome === 'AbortError') return `Outro ${toque() ? 'app' : 'programa'} está usando o microfone. Feche ele e tente de novo.`
  return toque() ? 'O microfone está bloqueado. Libere nas permissões do navegador.' : 'O microfone está bloqueado. Clique no cadeado ao lado do endereço e permita.'
}
export const EXEMPLOS_PEDIDO = 'Ex.: foque na parte da tarde · quero um corte só da história do brinco · mais engraçado, menos números · edição completa com ritmo rápido'
/** exemplo da revisão da Edição completa (um vídeo só, montado) */
export const EXEMPLOS_PEDIDO_EDICAO = 'Ex.: deixe mais rápido no começo e foque no final'

/** Campo "O que você quer neste vídeo?" com o botão de microfone (gravação no navegador, transcrição NO PC). */
export function CampoPedido({ id, valor, mudar, desativado, motivoDesativado, linhas = 3, exemplo = EXEMPLOS_PEDIDO }:
  { id: string; valor: string; mudar: (v: string) => void; desativado?: boolean; motivoDesativado?: string; linhas?: number; exemplo?: string }) {
  const [aviso, setAviso] = useState<{ tipo: 'erro' | 'info'; texto: string } | null>(null)
  return (
    <div>
      <div className="relative">
        <textarea id={id} rows={linhas} maxLength={600} disabled={desativado} value={valor} onChange={(e) => mudar(e.target.value)}
          placeholder={desativado ? motivoDesativado : exemplo}
          className="campo min-h-[84px] resize-y py-2 pr-14 leading-5 disabled:cursor-not-allowed disabled:opacity-60" />
        <div className="absolute right-2 top-2"><BotaoMicrofone desativado={desativado} aoAviso={setAviso} aoTexto={(t) => mudar(valor.trim() ? `${valor.trim()} ${t}` : t)} /></div>
      </div>
      <div className="mt-1 flex justify-between gap-3 text-[12px] leading-4 text-texto3">
        {aviso ? (
          <span role={aviso.tipo === 'erro' ? 'alert' : 'status'} className={aviso.tipo === 'erro' ? 'text-atencao' : 'text-texto2'}>
            {aviso.texto}{aviso.tipo === 'erro' && <button type="button" className="ml-1 font-medium underline" onClick={() => setAviso(null)}>Ok</button>}
          </span>
        ) : <span>{desativado ? motivoDesativado : 'Escreva, ou clique no microfone para gravar e clique de novo para parar. O app ouve no seu PC (sem internet) e põe o texto aqui para você conferir.'}</span>}
        <span className="num shrink-0">{valor.length}/600</span>
      </div>
    </div>
  )
}

type Estado = { fase: 'parado' } | { fase: 'abrindo' } | { fase: 'gravando'; inicio: number } | { fase: 'ouvindo' } | { fase: 'erro'; msg: string }

export function BotaoMicrofone({ aoTexto, desativado, aoAviso, exemploMock, rotulo, grande, destaque, curto: jeito, className, aoComecar, aoTerminar, transcrever, aoDemorar }:
  { aoTexto: (t: string, aviso: string | null) => void; desativado?: boolean; aoAviso?: (a: { tipo: 'erro' | 'info'; texto: string } | null) => void
    /** quem passa o som para texto (chat do Destaq Cut); sem isto, o de sempre */
    transcrever?: (som: Blob) => Promise<{ texto: string; aviso: string | null }>
    /** o que o modo de exemplo "ouve" */
    exemploMock?: string
    rotulo?: string
    /** botão largo, de 44 px, com o nome escrito (chat do Destaq Cut) */
    grande?: boolean
    /** com `grande`: a primeira vez, é a coisa mais chamativa da tela (cor cheia, linha inteira) */
    destaque?: boolean
    /** com `grande`, ao lado do campo (celular): parado, é estreito, com o nome ou só o desenho; gravando, ocupa a linha */
    curto?: 'nome' | 'icone'
    className?: string
    aoComecar?: () => void
    /** está demorando para escrever o que ouviu (null = acabou, ou a pessoa preferiu esperar) */
    aoDemorar?: (d: Demora | null) => void
    /** acabou: true = o texto chegou; false = desistiu ou deu erro */
    aoTerminar?: (ouviu: boolean) => void }) {
  const [estado, setEstado] = useState<Estado>({ fase: 'parado' })
  const [agora, setAgora] = useState(Date.now())
  const rec = useRef<MediaRecorder | null>(null)
  const partes = useRef<Blob[]>([])
  const fluxo = useRef<MediaStream | null>(null)
  const descartar = useRef(false)
  /** a gravação que vale: "Escrever" desiste da que está sendo ouvida, e o texto dela não cai mais no campo */
  const vez = useRef(0)
  const relogios = useRef<ReturnType<typeof setTimeout>[]>([])
  const [preparando, setPreparando] = useState(false)
  const pararRelogios = () => { relogios.current.forEach(clearTimeout); relogios.current = []; setPreparando(false); aoDemorar?.(null) }
  useEffect(() => {
    aoAviso?.(estado.fase === 'erro' ? { tipo: 'erro', texto: estado.msg }
      : estado.fase === 'gravando' ? { tipo: 'info', texto: `Gravando… fale o pedido e clique de novo para parar (até ${MAX_S} s).` }
      : estado.fase === 'ouvindo' ? { tipo: 'info', texto: 'Ouvindo a gravação no seu PC…' } : null)
  }, [estado.fase]) // eslint-disable-line react-hooks/exhaustive-deps

  const soltarMicrofone = () => { fluxo.current?.getTracks().forEach((t) => t.stop()); fluxo.current = null }
  useEffect(() => () => { vez.current++; relogios.current.forEach(clearTimeout); try { rec.current?.stop() } catch { /* já parado */ } soltarMicrofone() }, [])
  useEffect(() => {
    if (estado.fase !== 'gravando') return
    const t = setInterval(() => {
      setAgora(Date.now())
      if (Date.now() - estado.inicio > MAX_S * 1000) parar()
    }, 250)
    return () => clearInterval(t)
  }, [estado]) // eslint-disable-line react-hooks/exhaustive-deps

  async function enviar(blob: Blob) {
    const eu = ++vez.current
    setEstado({ fase: 'ouvindo' })
    const avisarDemora = () => {
      if (!aoDemorar) return
      relogios.current.push(setTimeout(() => aoDemorar({
        esperar: () => { aoDemorar(null); avisarDemora() },
        escrever: () => { vez.current++; pararRelogios(); setEstado({ fase: 'parado' }); aoTerminar?.(false) },
      }), DEMORA_MS))
    }
    if (grande && !jaOuviu) relogios.current.push(setTimeout(() => setPreparando(true), PRIMEIRA_MS))
    avisarDemora()
    try {
      let texto: string, aviso: string | null = null
      if (transcrever) {
        const r = await transcrever(blob)
        texto = r.texto
        aviso = r.aviso || null
      } else if (MOCK) {
        await new Promise((r) => setTimeout(r, 900))
        texto = exemploMock ?? 'quero um corte só da história do brinco, mais engraçado'
      } else {
        const tipo = blob.type.includes('ogg') ? 'ogg' : blob.type.includes('mp4') ? 'm4a' : 'webm'
        const r = await enviarArquivo('/api/transcrever_pedido', new File([blob], `pedido.${tipo}`, { type: blob.type || 'audio/webm' })).promessa as { texto: string }
        texto = r.texto
      }
      if (eu !== vez.current) return
      jaOuviu = true
      pararRelogios()
      aoTexto(texto, aviso)
      setEstado({ fase: 'parado' })
      aoTerminar?.(true)
    } catch (e) {
      if (eu !== vez.current) return
      pararRelogios()
      setEstado({ fase: 'erro', msg: String((e as Error)?.message ?? e) })
      aoTerminar?.(false)
    }
  }

  async function gravar() {
    aoComecar?.()
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setEstado({ fase: 'erro', msg: 'Este navegador não grava áudio. Digite o pedido.' })
      aoTerminar?.(false)
      return
    }
    const eu = ++vez.current
    setEstado({ fase: 'abrindo' })
    try {
      const s = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })
      if (eu !== vez.current) { s.getTracks().forEach((x) => x.stop()); return }      // a tela fechou enquanto o navegador perguntava
      fluxo.current = s
      descartar.current = false
      const tipo = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/webm'].find((t) => MediaRecorder.isTypeSupported(t))
      const r = new MediaRecorder(s, tipo ? { mimeType: tipo, audioBitsPerSecond: 32000 } : undefined)
      partes.current = []
      r.ondataavailable = (e) => { if (e.data.size) partes.current.push(e.data) }
      r.onstop = () => {
        soltarMicrofone()
        const blob = new Blob(partes.current, { type: r.mimeType || 'audio/webm' })
        if (descartar.current) { setEstado({ fase: 'parado' }); aoTerminar?.(false) }
        else if (blob.size < 800) { setEstado({ fase: 'erro', msg: toque() ? 'A gravação ficou curta demais. Toque para gravar, fale e toque de novo para parar.' : 'A gravação ficou curta demais. Clique para gravar, fale e clique de novo para parar.' }); aoTerminar?.(false) }
        else void enviar(blob)
      }
      rec.current = r
      r.start(1000)
      setEstado({ fase: 'gravando', inicio: Date.now() })
      setAgora(Date.now())
    } catch (e) {
      soltarMicrofone()
      setEstado({ fase: 'erro', msg: porQueNaoAbriu(e) })
      aoTerminar?.(false)
    }
  }
  function parar() {
    try { if (rec.current && rec.current.state !== 'inactive') rec.current.stop() } catch { soltarMicrofone() }
  }

  if (grande) {
    const s = estado.fase === 'gravando' ? Math.min(MAX_S, Math.floor((agora - estado.inicio) / 1000)) : 0
    if (estado.fase === 'gravando') {
      return (
        <div className="flex min-w-0 flex-1 items-center gap-2">
          <button type="button" onClick={parar} aria-label="Pronto, parar de gravar"
            className={`${destaque ? 'h-14 min-[1280px]:h-16' : 'h-11'} inline-flex min-w-0 flex-1 items-center justify-center gap-2 rounded-[10px] border border-erro bg-erro/15 px-3 text-[14px] font-semibold text-texto`}>
            <span className="h-2.5 w-2.5 shrink-0 animate-pulse rounded-full bg-erro" aria-hidden />Ouvindo <span className="num">0:{String(s).padStart(2, '0')}</span>
            <span className="ml-1 inline-flex items-center gap-1.5 border-l border-erro/40 pl-2.5"><Square className="h-3 w-3" fill="currentColor" aria-hidden />Pronto</span>
          </button>
          <button type="button" onClick={() => { descartar.current = true; parar() }} aria-label="Descartar a gravação" title="Descartar a gravação"
            className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-[10px] border border-linha text-texto2 transition-colors hover:border-linha2 hover:bg-painel2 hover:text-texto"><X className="h-4 w-4" /></button>
        </div>
      )
    }
    const abrindo = estado.fase === 'abrindo', ouvindo = estado.fase === 'ouvindo' || abrindo, curto = ouvindo ? undefined : jeito
    return (
      <button type="button" onClick={gravar} disabled={desativado || ouvindo} aria-label={curto === 'icone' ? rotulo ?? 'Falar' : undefined} title={ouvindo ? undefined : `Clique, fale e clique de novo (até ${MAX_S} s)`}
        className={cx('inline-flex items-center justify-center whitespace-nowrap rounded-[10px] font-semibold transition-[background-color,transform] duration-150 active:scale-[.98] disabled:cursor-not-allowed',
          destaque ? 'h-14 min-[1280px]:h-16 basis-full gap-2.5 bg-primario text-[18px] text-primario-texto hover:bg-primario-hover active:bg-primario-pressionado disabled:bg-painel3 disabled:text-texto2'
            : 'h-11 gap-2 border border-primario-borda bg-painel3 text-[15px] text-texto hover:bg-primario-fundo disabled:border-linha2 disabled:text-texto2', curto === 'icone' ? 'w-11 shrink-0' : curto ? 'min-w-[92px] shrink-0 px-3' : 'min-w-0 flex-1 px-3', className)}>
        {ouvindo ? <Loader2 className="h-[18px] w-[18px] animate-spin" aria-hidden /> : <Mic className={destaque ? 'h-6 w-6' : 'h-[18px] w-[18px]'} aria-hidden />}{ouvindo ? <span role="status" className="truncate">{abrindo || preparando ? 'Preparando o microfone…' : 'Escrevendo…'}</span> : curto === 'icone' ? null : rotulo ?? 'Falar'}
      </button>
    )
  }

  const seg = estado.fase === 'gravando' ? Math.min(MAX_S, Math.floor((agora - estado.inicio) / 1000)) : 0
  return (
    <div className="flex flex-col items-end gap-1">
      {estado.fase === 'gravando' ? (
        <button type="button" onClick={parar} aria-label="Parar a gravação"
          className="inline-flex h-9 items-center gap-1.5 rounded-[10px] bg-erro px-2.5 text-[13px] font-semibold text-white shadow-flutua">
          <span className="h-2 w-2 animate-pulse rounded-full bg-white" aria-hidden /><Square className="h-3.5 w-3.5" fill="currentColor" />
          <span className="num">0:{String(seg).padStart(2, '0')}</span>
        </button>
      ) : (
        <button type="button" onClick={gravar} disabled={desativado || estado.fase === 'ouvindo' || estado.fase === 'abrindo'}
          aria-label={estado.fase === 'ouvindo' ? 'Ouvindo a gravação…' : rotulo ?? 'Falar o pedido (microfone)'}
          title={estado.fase === 'ouvindo' ? 'Transcrevendo no seu PC…' : `Clique para gravar e clique de novo para parar (até ${MAX_S} s)`}
          className={cx('inline-flex h-9 w-9 items-center justify-center rounded-[10px] border transition-colors disabled:cursor-not-allowed disabled:opacity-50',
            'border-linha2 bg-painel2 text-texto2 hover:border-texto3 hover:text-texto')}>
          {estado.fase === 'ouvindo' ? <Loader2 className="h-4 w-4 animate-spin" /> : <Mic className="h-4 w-4" />}
        </button>
      )}
    </div>
  )
}
