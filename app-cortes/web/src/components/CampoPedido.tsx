import { useEffect, useRef, useState } from 'react'
import { Loader2, Mic, Square } from 'lucide-react'
import { MOCK, enviarArquivo } from '../api/client'
import { cx } from '../lib/formato'

const MAX_S = 60
export const EXEMPLOS_PEDIDO = 'Ex.: foque nas corridas da noite · quero um corte só da história do brinco · mais engraçado, menos números · edição completa com ritmo rápido'
/** exemplo da revisão da Edição completa (um vídeo só, montado) */
export const EXEMPLOS_PEDIDO_EDICAO = 'Ex.: deixe mais rápido no começo e foque no fechamento do dia'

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

type Estado = { fase: 'parado' } | { fase: 'gravando'; inicio: number } | { fase: 'ouvindo' } | { fase: 'erro'; msg: string }

export function BotaoMicrofone({ aoTexto, desativado, aoAviso }:
  { aoTexto: (t: string) => void; desativado?: boolean; aoAviso?: (a: { tipo: 'erro' | 'info'; texto: string } | null) => void }) {
  const [estado, setEstado] = useState<Estado>({ fase: 'parado' })
  const [agora, setAgora] = useState(Date.now())
  const rec = useRef<MediaRecorder | null>(null)
  const partes = useRef<Blob[]>([])
  const fluxo = useRef<MediaStream | null>(null)
  useEffect(() => {
    aoAviso?.(estado.fase === 'erro' ? { tipo: 'erro', texto: estado.msg }
      : estado.fase === 'gravando' ? { tipo: 'info', texto: `Gravando… fale o pedido e clique de novo para parar (até ${MAX_S} s).` }
      : estado.fase === 'ouvindo' ? { tipo: 'info', texto: 'Ouvindo a gravação no seu PC…' } : null)
  }, [estado.fase]) // eslint-disable-line react-hooks/exhaustive-deps

  const soltarMicrofone = () => { fluxo.current?.getTracks().forEach((t) => t.stop()); fluxo.current = null }
  useEffect(() => () => { try { rec.current?.stop() } catch { /* já parado */ } soltarMicrofone() }, [])
  useEffect(() => {
    if (estado.fase !== 'gravando') return
    const t = setInterval(() => {
      setAgora(Date.now())
      if (Date.now() - estado.inicio > MAX_S * 1000) parar()
    }, 250)
    return () => clearInterval(t)
  }, [estado]) // eslint-disable-line react-hooks/exhaustive-deps

  async function enviar(blob: Blob) {
    setEstado({ fase: 'ouvindo' })
    try {
      let texto: string
      if (MOCK) {
        await new Promise((r) => setTimeout(r, 900))
        texto = 'quero um corte só da história do brinco, mais engraçado'
      } else {
        const tipo = blob.type.includes('ogg') ? 'ogg' : blob.type.includes('mp4') ? 'm4a' : 'webm'
        const r = await enviarArquivo('/api/transcrever_pedido', new File([blob], `pedido.${tipo}`, { type: blob.type || 'audio/webm' })).promessa as { texto: string }
        texto = r.texto
      }
      aoTexto(texto)
      setEstado({ fase: 'parado' })
    } catch (e) {
      setEstado({ fase: 'erro', msg: String((e as Error)?.message ?? e) })
    }
  }

  async function gravar() {
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setEstado({ fase: 'erro', msg: 'Este navegador não grava áudio. Digite o pedido.' })
      return
    }
    try {
      const s = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })
      fluxo.current = s
      const tipo = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/webm'].find((t) => MediaRecorder.isTypeSupported(t))
      const r = new MediaRecorder(s, tipo ? { mimeType: tipo, audioBitsPerSecond: 32000 } : undefined)
      partes.current = []
      r.ondataavailable = (e) => { if (e.data.size) partes.current.push(e.data) }
      r.onstop = () => {
        soltarMicrofone()
        const blob = new Blob(partes.current, { type: r.mimeType || 'audio/webm' })
        if (blob.size < 800) setEstado({ fase: 'erro', msg: 'A gravação ficou curta demais. Clique para gravar, fale e clique de novo para parar.' })
        else void enviar(blob)
      }
      rec.current = r
      r.start(1000)
      setEstado({ fase: 'gravando', inicio: Date.now() })
      setAgora(Date.now())
    } catch (e) {
      soltarMicrofone()
      const nome = (e as DOMException)?.name
      setEstado({ fase: 'erro', msg: nome === 'NotFoundError' || nome === 'OverconstrainedError'
        ? 'Não achei nenhum microfone neste PC. Conecte um (o do fone serve) e tente de novo.'
        : 'Libere o microfone no navegador: clique no cadeado ao lado do endereço e permita o Microfone.' })
    }
  }
  function parar() {
    try { if (rec.current && rec.current.state !== 'inactive') rec.current.stop() } catch { soltarMicrofone() }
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
        <button type="button" onClick={gravar} disabled={desativado || estado.fase === 'ouvindo'}
          aria-label={estado.fase === 'ouvindo' ? 'Ouvindo a gravação…' : 'Falar o pedido (microfone)'}
          title={estado.fase === 'ouvindo' ? 'Transcrevendo no seu PC…' : `Clique para gravar e clique de novo para parar (até ${MAX_S} s)`}
          className={cx('inline-flex h-9 w-9 items-center justify-center rounded-[10px] border transition-colors disabled:cursor-not-allowed disabled:opacity-50',
            'border-linha2 bg-painel2 text-texto2 hover:border-texto3 hover:text-texto')}>
          {estado.fase === 'ouvindo' ? <Loader2 className="h-4 w-4 animate-spin" /> : <Mic className="h-4 w-4" />}
        </button>
      )}
    </div>
  )
}
