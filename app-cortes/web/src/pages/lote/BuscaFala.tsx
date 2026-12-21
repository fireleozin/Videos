import { useEffect, useRef, useState } from 'react'
import { Play, Scissors, Search, X } from 'lucide-react'
import type { Trecho, VideoLote } from '../../api/types'
import { apiLegenda } from '../../api/legendaApi'
import type { RespostaBusca } from '../../api/legendaApi'
import { Botao, BotaoIcone, Cartao } from '../../components/ui'
import { cx, mmss } from '../../lib/formato'

/** R3 (1.6.2): "Buscar na fala". Acha uma palavra ou frase em todos os vídeos do lote, pelas transcrições que o app já
 *  fez (sem IA, sem acento, número escrito de qualquer jeito). Tocar ouve o momento; "Criar corte daqui" abre o
 *  "Meus trechos" já marcado. */
export function BuscaFala({ loteId, videos, aoTocar, aoCriar, className }: {
  loteId: string
  className?: string
  videos: VideoLote[]
  aoTocar: (video: string, inicio: number, fim: number) => void
  aoCriar?: (t: Trecho) => void
}) {
  const [q, setQ] = useState('')
  const [res, setRes] = useState<RespostaBusca | null>(null)
  const [buscando, setBuscando] = useState(false)
  const [erro, setErro] = useState<string | null>(null)
  const seq = useRef(0)
  useEffect(() => {
    const termo = q.trim()
    if (termo.length < 2) { setRes(null); setErro(null); return }
    const n = ++seq.current
    const t = setTimeout(() => {
      setBuscando(true)
      apiLegenda.buscar(termo, loteId)
        .then((r) => { if (n === seq.current) { setRes(r); setErro(null) } })
        .catch((e) => { if (n === seq.current) setErro(e instanceof Error ? e.message : String(e)) })
        .finally(() => { if (n === seq.current) setBuscando(false) })
    }, 350)
    return () => clearTimeout(t)
  }, [q, loteId])
  const varios = videos.length > 1

  return (
    <Cartao className={cx('px-4 py-3', className)}>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
      <label htmlFor={`busca-fala-${loteId}`} className="shrink-0 text-[13px] font-medium text-texto">Buscar na fala</label>
      <div className="relative min-w-[220px] flex-1">
        <Search className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-texto3" aria-hidden />
        <input id={`busca-fala-${loteId}`} value={q} onChange={(e) => setQ(e.target.value)} maxLength={120} autoComplete="off"
          placeholder="Uma palavra ou frase: “não acredito”, um nome, um valor…" className="campo h-9 pl-8 pr-9 text-[14px]"
          onKeyDown={(e) => { if (e.key === 'Escape') setQ('') }} />
        {q && <BotaoIcone icone={X} rotulo="Limpar a busca" onClick={() => setQ('')} className="absolute right-0.5 top-1/2 h-8 w-8 -translate-y-1/2" />}
      </div>
      </div>
      <div aria-live="polite" className={q.trim().length >= 2 ? 'mt-2' : undefined}>
        {erro && <p className="text-[13px] text-erro">{erro}</p>}
        {!erro && buscando && !res && <p className="text-[13px] text-texto3">Procurando nos {videos.length > 1 ? `${videos.length} vídeos` : 'vídeo'}…</p>}
        {!erro && res && !res.resultados.length && (
          <p className="text-[13px] leading-5 text-texto2">Ninguém falou “{res.q}” nos vídeos deste lote. <span className="text-texto3">Tente outra palavra ou só o começo dela.</span></p>
        )}
        {!erro && res && res.resultados.length > 0 && (
          <>
            <p className="mb-1.5 text-[12px] text-texto3">
              {res.total === 1 ? '1 vez' : `${res.total} vezes`}{res.mais ? ` (mostrando ${res.resultados.length})` : ''} · acha mesmo sem acento
            </p>
            <ol className="max-h-[300px] space-y-1 overflow-y-auto pr-1">
              {res.resultados.map((r, i) => (
                <li key={`${r.video}-${r.inicio}-${i}`} className="flex items-start gap-2 rounded-lg px-2 py-1.5 hover:bg-painel2">
                  <Botao tam="sm" variante="suave" icone={Play} className="shrink-0" title="Ouvir este momento no vídeo original"
                    aria-label={`Ouvir ${varios ? `o vídeo ${r.video_n} em ` : ''}${mmss(r.inicio)}`}
                    onClick={() => aoTocar(r.video, Math.max(0, r.inicio - 1.5), r.fim + 4)}>Ouvir</Botao>
                  <div className="min-w-0 flex-1 pt-1">
                    <span className="num mr-1.5 text-[12px] text-texto3">{varios ? `Vídeo ${r.video_n} · ` : ''}{mmss(r.inicio)}</span>
                    <span className="text-[13px] leading-5 text-texto2">
                      {r.antes && <>…{r.antes} </>}<mark className="rounded bg-primario-fundo px-0.5 font-semibold text-texto">{r.achado}</mark>{r.depois && <> {r.depois}…</>}
                    </span>
                    {r.cortes.length > 0 && (
                      <span className="mt-0.5 block text-[12px] text-texto3">
                        Já está {r.cortes.length === 1 ? 'no corte' : 'nos cortes'} {r.cortes.map((c) => c.horario || c.id).join(', ')}
                      </span>
                    )}
                  </div>
                  {aoCriar && (
                    <Botao tam="sm" variante="secundario" icone={Scissors} className="shrink-0"
                      title={`Abre o “Meus trechos” com ${mmss(r.frase_ini)} a ${mmss(r.frase_fim)} marcado (dá para ajustar)`}
                      onClick={() => aoCriar({ video: r.video, inicio: r.frase_ini, fim: r.frase_fim })}>Criar corte daqui</Botao>
                  )}
                </li>
              ))}
            </ol>
          </>
        )}
      </div>
    </Cartao>
  )
}
