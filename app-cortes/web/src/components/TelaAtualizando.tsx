import { useEffect, useRef, useState } from 'react'
import { AlertTriangle, RotateCcw } from 'lucide-react'
import { MOCK } from '../api/client'
import { LogoDestaq } from './LogoDestaq'
import { Botao } from './ui'

const EVENTO = 'destaq:atualizando'
interface Pedido { versao: string; atual?: string | null }
/** O app aceitou atualizar: a tela inteira passa a dizer o que está acontecendo, até ele voltar. */
export const mostrarAtualizando = (p: Pedido) => window.dispatchEvent(new CustomEvent<Pedido>(EVENTO, { detail: p }))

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
  const caixa = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const ouvir = (e: Event) => { setFase('fechando'); setSegundos(0); setPedido((e as CustomEvent<Pedido>).detail) }
    window.addEventListener(EVENTO, ouvir)
    return () => window.removeEventListener(EVENTO, ouvir)
  }, [])

  useEffect(() => {
    if (!pedido) return
    caixa.current?.focus()
    let vivo = true
    let caiu = false
    const inicio = Date.now()
    const relogio = setInterval(() => setSegundos(Math.round((Date.now() - inicio) / 1000)), 1000)
    const voltar = () => { setFase('voltou'); setTimeout(() => window.location.reload(), 900) }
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
            if (caiu || d.versao === pedido.versao) return voltar()
            if (Date.now() - inicio > NAO_FECHOU_S * 1000) setFase('nao_fechou')
          }
        } catch {
          caiu = true
          if (vivo) setFase('trocando')
        }
      }
      if (vivo) proxima = setTimeout(conferir, CADA_MS)
    }
    let proxima = setTimeout(conferir, CADA_MS)
    return () => { vivo = false; clearInterval(relogio); clearTimeout(proxima) }
  }, [pedido])

  if (!pedido) return null
  const parado = fase === 'nao_fechou'
  const etapas = [
    { nome: 'Fechando o app', feita: fase !== 'fechando' },
    { nome: `Baixando e instalando a versão ${pedido.versao}`, feita: fase === 'voltou' },
    { nome: 'Abrindo de novo', feita: false },
  ]
  const atual = fase === 'fechando' ? 0 : fase === 'trocando' ? 1 : 2
  return (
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
              <div className="h-full w-1/3 animate-vaivem rounded-full bg-primario motion-reduce:w-full motion-reduce:animate-pulse" />
            </div>
            <ol className="mx-auto mt-5 w-fit space-y-1.5 text-left text-[14px]">
              {etapas.map((e, i) => (
                <li key={e.nome} aria-current={i === atual ? 'step' : undefined} className={i === atual ? 'font-medium text-texto' : 'text-texto3'}>
                  <span aria-hidden className="mr-2 inline-block w-4 text-center">{e.feita ? '✓' : i === atual ? '•' : ''}</span>{e.nome}
                </li>
              ))}
            </ol>
            <p className="num mt-4 text-[13px] text-texto3">Há {tempo(segundos)} · costuma levar de 1 a 5 minutos</p>
            <p className="mt-4 rounded-xl border border-linha bg-painel px-4 py-3 text-[13px] leading-5 text-texto2">
              O app volta sozinho. <span className="font-medium text-texto">Não clique no atalho e não desligue o PC</span> até ele abrir. Seus lotes e vídeos continuam guardados.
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
    </div>
  )
}
