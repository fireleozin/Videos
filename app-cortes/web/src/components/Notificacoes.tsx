import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, ArrowRightCircle, Bell, CheckCircle2, Download, PartyPopper } from 'lucide-react'
import { abrirNovidades, versaoDasNovidades } from './ModalNovidades'
import { api } from '../api/client'
import type { Evento } from '../api/types'
import { useFora } from '../lib/hooks'
import { cx } from '../lib/formato'
import { useApp } from '../lib/contexto'

const CHAVE_VISTO = 'notificacoes-vistas-ate'

function lerVisto(): number {
  try { return Number(localStorage.getItem(CHAVE_VISTO)) || 0 } catch { return 0 }
}

function haQuanto(seg: number): string {
  const d = Math.max(0, Date.now() / 1000 - seg)
  if (d < 60) return 'agora'
  if (d < 3600) return `há ${Math.floor(d / 60)} min`
  if (d < 86400) return `há ${Math.floor(d / 3600)} h`
  return new Date(seg * 1000).toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' })
}

/** Sininho no topo: cada mudança de etapa dos lotes (baixando → ouvindo → escolhendo → crítico → prévias →
 *  revisão → vídeos prontos), downloads prontos e erros. Fica só dentro do app. */
export function Notificacoes() {
  const { sistema } = useApp()
  const [eventos, setEventos] = useState<Evento[]>([])
  const [aberto, setAberto] = useState(false)
  const [visto, setVisto] = useState(lerVisto)
  const [pulsar, setPulsar] = useState(false)
  const ultimo = useRef(0)
  const caixa = useFora<HTMLDivElement>(aberto, () => setAberto(false))

  useEffect(() => {
    let vivo = true
    const buscar = () => api.eventos().then((l) => {
      if (!vivo) return
      setEventos(l)
      const novo = l[0]?.quando ?? 0
      if (ultimo.current && novo > ultimo.current) {
        setPulsar(true)
        setTimeout(() => setPulsar(false), 2400)
      }
      ultimo.current = novo
    }).catch(() => {})
    buscar()
    const t = setInterval(buscar, 4000)
    return () => { vivo = false; clearInterval(t) }
  }, [])

  const naoLidas = eventos.filter((e) => e.quando > visto).length

  function alternar() {
    const abrir = !aberto
    setAberto(abrir)
    if (abrir && eventos[0]) {
      const ate = eventos[0].quando
      setTimeout(() => {           // marca como lidas depois de abrir (o destaque das novas aparece uma vez)
        setVisto(ate)
        try { localStorage.setItem(CHAVE_VISTO, String(ate)) } catch { /* sem armazenamento */ }
      }, 1500)
    }
  }

  return (
    <div ref={caixa} className="relative">
      <button type="button" onClick={alternar} aria-expanded={aberto} aria-haspopup="dialog"
        aria-label={naoLidas ? `Novidades: ${naoLidas} não lidas` : 'Novidades'}
        className={cx('relative flex h-8 w-8 items-center justify-center rounded-full border border-linha bg-painel text-texto2 transition-colors hover:border-linha2 hover:text-texto',
          aberto && 'border-linha2 text-texto')}>
        <Bell className={cx('h-[17px] w-[17px]', pulsar && 'animate-sino motion-reduce:animate-none text-primario-claro')} />
        {naoLidas > 0 && (
          <span className="num absolute -right-1 -top-1 min-w-[18px] rounded-full bg-primario px-1 text-center text-[11px] font-semibold leading-[18px] text-primario-texto">
            {naoLidas > 9 ? '9+' : naoLidas}
          </span>
        )}
      </button>
      {aberto && (
        <div role="dialog" aria-label="Novidades"
          className="absolute right-0 top-10 z-50 w-[360px] animate-entra overflow-hidden rounded-2xl border border-linha2 bg-painel shadow-flutua">
          <div className="flex items-center justify-between border-b border-linha px-4 py-3">
            <span className="text-[14px] font-semibold">Novidades</span>
            <span className="text-[12px] text-texto3">etapas dos lotes e downloads</span>
          </div>
          {/* as novidades da versão ficam guardadas aqui (a janela abre sozinha só uma vez) */}
          <button type="button" onClick={() => { setAberto(false); abrirNovidades() }}
            className="flex w-full items-center gap-3 border-b border-linha px-4 py-3 text-left hover:bg-painel2">
            <PartyPopper className="h-4 w-4 shrink-0 text-primario-claro" aria-hidden />
            <span className="min-w-0 flex-1">
              <span className="block text-[13px] font-medium">Novidades da versão {versaoDasNovidades(sistema?.versao)}</span>
              <span className="block text-[12px] text-texto2">O que o app passou a fazer e onde fica cada coisa</span>
            </span>
          </button>
          {eventos.length === 0 ? (
            <p className="px-4 py-8 text-center text-[13px] text-texto3">Nada por enquanto. Quando um lote mudar de etapa ou um download terminar, aparece aqui.</p>
          ) : (
            <ul className="max-h-[420px] divide-y divide-linha overflow-y-auto">
              {eventos.map((e, i) => {
                const Icone = e.nivel === 'erro' ? AlertTriangle : e.nivel === 'ok' ? CheckCircle2 : e.tipo === 'download' ? Download : ArrowRightCircle
                const conteudo = (
                  <div className="relative flex gap-3 px-4 py-3">
                    {e.quando > visto && <span aria-label="nova" className="absolute left-1.5 top-[18px] h-1.5 w-1.5 rounded-full bg-primario-contorno" />}
                    <Icone className={cx('mt-0.5 h-4 w-4 shrink-0',
                      e.nivel === 'erro' ? 'text-erro' : e.nivel === 'ok' ? 'text-sucesso' : 'text-primario-claro')} />
                    <div className="min-w-0 flex-1">
                      <div className="flex items-baseline justify-between gap-2">
                        <span className="truncate text-[13px] font-medium">{e.titulo}</span>
                        <span className="shrink-0 text-[11px] text-texto3">{haQuanto(e.quando)}</span>
                      </div>
                      {e.texto && <div className="mt-0.5 line-clamp-2 text-[12px] leading-[17px] text-texto2">{e.texto}</div>}
                    </div>
                  </div>
                )
                return (
                  <li key={`${e.quando}-${i}`}>
                    {e.lote
                      ? <Link to={`/lotes/${encodeURIComponent(e.lote)}`} onClick={() => setAberto(false)} className="block hover:bg-painel2">{conteudo}</Link>
                      : e.tipo === 'download'
                        ? <Link to="/baixar" onClick={() => setAberto(false)} className="block hover:bg-painel2">{conteudo}</Link>
                        : conteudo}
                  </li>
                )
              })}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}
