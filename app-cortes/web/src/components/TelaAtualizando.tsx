import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { AlertTriangle, RotateCcw } from 'lucide-react'
import { MOCK } from '../api/client'
import { liberarSaida } from '../lib/sairSemSalvar'
import { LogoDestaq } from './LogoDestaq'
import { Botao } from './ui'

const EVENTO = 'destaq:atualizando'
const FECHANDO = 'destaq:fechando'
interface Pedido { versao: string; atual?: string | null; /** "quando terminar": a tela só aparece quando o app fechar para trocar */ esperando?: boolean }
/** O app aceitou atualizar: a tela inteira passa a dizer o que está acontecendo, até ele voltar. */
export const mostrarAtualizando = (p: Pedido) => window.dispatchEvent(new CustomEvent<Pedido>(EVENTO, { detail: p }))

/** A pessoa mandou fechar o app: não é atualização. */
export const avisarQueFechou = () => window.dispatchEvent(new Event(FECHANDO))

const CADA_MS = 2000
const DEMORANDO_S = 6 * 60
const NAO_FECHOU_S = 2 * 60

type Fase = 'fechando' | 'trocando' | 'voltou' | 'nao_fechou'
const tempo = (s: number) => (s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, '0')} s`)

/** Tela cheia enquanto o app se atualiza. O programa fecha para trocar os arquivos, então não há porcentagem de verdade: ela mostra a
 *  etapa e há quanto tempo está nela, em vez de inventar um número. Quando o app responde de novo, a página se recarrega sozinha. */
export function TelaAtualizando() {
  const [pedido, setPedido] = useState<Pedido | null>(null)
  const [fase, setFase] = useState<Fase>('fechando')
  const [segundos, setSegundos] = useState(0)
  const [visivel, setVisivel] = useState(false)
  const [presa, setPresa] = useState(false)
  const caixa = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const ouvir = (e: Event) => { const p = (e as CustomEvent<Pedido>).detail; setFase('fechando'); setSegundos(0); setPresa(false); setVisivel(!p.esperando); setPedido(p) }
    const largar = () => { setPedido(null); setVisivel(false) }
    window.addEventListener(EVENTO, ouvir)
    window.addEventListener(FECHANDO, largar)
    return () => { window.removeEventListener(EVENTO, ouvir); window.removeEventListener(FECHANDO, largar) }
  }, [])

  useEffect(() => {
    if (!pedido) return
    let vivo = true
    let falhas = 0        // uma consulta perdida não é o app fechado
    let inicio = Date.now()
    let trocando = false
    const relogio = setInterval(() => setSegundos(Math.round((Date.now() - inicio) / 1000)), 1000)
    const voltar = () => { setFase('voltou'); liberarSaida(); setTimeout(() => window.location.reload(), 900); setTimeout(() => vivo && setPresa(true), 5000) }
    const conferir = async () => {
      if (MOCK) {
        const s = (Date.now() - inicio) / 1000
        if (s > 9) return voltar()
        if (s > 3) setFase('trocando')
      } else {
        try {
          const r = await fetch('/api/saude', { cache: 'no-store', signal: AbortSignal.timeout(4000) })
          const d = await r.json() as { app?: string; versao?: string }
          // voltou: na versão nova ou, se a troca não deu certo, na de antes (a página recarregada diz qual foi)
          if (vivo && d.app === 'estudio-de-cortes') {
            falhas = 0
            if (trocando || d.versao === pedido.versao) return voltar()
            if (!pedido.esperando && Date.now() - inicio > NAO_FECHOU_S * 1000) setFase('nao_fechou')
          }
        } catch {
          if (vivo && ++falhas >= 2 && !trocando) {
            trocando = true
            if (pedido.esperando) inicio = Date.now()
            setVisivel(true)
            setFase('trocando')
          }
        }
      }
      if (vivo) proxima = setTimeout(conferir, CADA_MS)
    }
    let proxima = setTimeout(conferir, CADA_MS)
    return () => { vivo = false; clearInterval(relogio); clearTimeout(proxima) }
  }, [pedido])

  // o resto do app fica fora do alcance do teclado enquanto a tela cheia está aberta
  useEffect(() => {
    if (!visivel) return
    const raiz = document.getElementById('root')
    raiz?.setAttribute('inert', '')
    caixa.current?.focus()
    return () => raiz?.removeAttribute('inert')
  }, [visivel])

  if (!pedido || !visivel) return null
  const parado = fase === 'nao_fechou'
  const etapas = [
    { nome: 'Fechando o app', feita: fase !== 'fechando' },
    { nome: `Baixando e instalando a versão ${pedido.versao}`, feita: fase === 'voltou' },
    { nome: 'Abrindo de novo', feita: false },
  ]
  const atual = fase === 'fechando' ? 0 : fase === 'trocando' ? 1 : 2
  return createPortal(
    <div ref={caixa} role="alertdialog" aria-modal="true" aria-labelledby="atualizando-titulo" tabIndex={-1}
      className="fixed inset-0 z-[90] flex items-center justify-center bg-fundo/95 px-6 outline-none backdrop-blur-sm">
      <div className="w-full max-w-md text-center">
        <LogoDestaq className="mx-auto block h-12 w-auto" titulo={false} />
        <h2 id="atualizando-titulo" className="mt-7 text-[20px] font-semibold text-texto" aria-live="polite">
          {parado ? 'A atualização não começou' : fase === 'voltou' ? 'Pronto, abrindo…' : `Atualizando para a versão ${pedido.versao}`}
        </h2>
        {parado ? (
          <>
            <p className="mt-2 text-[14px] leading-6 text-texto2">O app continua aberto na versão de antes e nada foi mudado. Tente de novo em alguns minutos.</p>
            <Botao variante="primario" icone={RotateCcw} className="mt-5" onClick={() => window.location.reload()}>Voltar ao app</Botao>
          </>
        ) : (
          <>
            <div className="mt-5 h-1.5 overflow-hidden rounded-full bg-painel3" role="progressbar" aria-label="Atualização em andamento">
              <div className="h-full w-1/3 animate-vaivem rounded-full bg-primario shadow-fio motion-reduce:w-full motion-reduce:animate-pulse" />
            </div>
            <ol className="mx-auto mt-5 w-fit space-y-1.5 text-left text-[14px]">
              {etapas.map((e, i) => (
                <li key={e.nome} aria-current={i === atual ? 'step' : undefined} className={i === atual ? 'font-medium text-texto' : 'text-texto3'}>
                  <span aria-hidden className="mr-2 inline-block w-4 text-center">{e.feita ? '✓' : i === atual ? '•' : ''}</span>{e.nome}
                </li>
              ))}
            </ol>
            {presa && <Botao variante="primario" icone={RotateCcw} className="mt-5" onClick={() => window.location.reload()}>Abrir o app</Botao>}
            <p className="num mt-4 text-[13px] text-texto3">Há {tempo(segundos)} · costuma levar de 1 a 5 minutos</p>
            <p className="mt-4 rounded-xl border border-linha bg-painel px-4 py-3 text-[13px] leading-5 text-texto2">
              O app volta sozinho. <span className="font-medium text-texto">Não clique no atalho e não desligue o PC</span> até ele abrir. Seus lotes e vídeos continuam guardados.
              {pedido.esperando && ' Se foi você que fechou o app agora, pode abrir pelo atalho.'}
            </p>
            {segundos > DEMORANDO_S && (
              <p className="mt-3 flex items-start gap-2 rounded-xl border border-atencao/30 bg-atencao/[0.07] px-4 py-3 text-left text-[13px] leading-5 text-texto2">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-atencao" aria-hidden />
                <span>Está demorando mais que o normal; internet lenta ou antivírus podem segurar. Se passar de 15 minutos, abra o Destaq pelo atalho: se algo deu errado, ele volta na versão de antes.</span>
              </p>
            )}
          </>
        )}
      </div>
    </div>, document.body)
}
