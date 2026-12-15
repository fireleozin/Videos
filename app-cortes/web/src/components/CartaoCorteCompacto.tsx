import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { Flag, Play, Plus, Replace, ShieldAlert, Split } from 'lucide-react'
import type { Corte } from '../api/types'
import { cx, duracaoLonga } from '../lib/formato'
import { useFora } from '../lib/hooks'
import { Miniatura } from './Midia'
import { Botao, NotaPalavra } from './ui'

/** Uma linha de "Mais sugestões": miniatura, nota, gancho, duração, motivo e as 3 ações. */
export function CartaoCorteCompacto({ c, miniatura, motivo, aoPrevia, trocarPor, aoTrocar, aoAdicionar, ocupado, selecionado }: {
  c: Corte
  miniatura: string | null | undefined
  /** uma linha: por que é uma boa ideia */
  motivo: string
  /** toca o trecho (a prévia pronta, ou o vídeo original no ponto certo) */
  aoPrevia: () => void
  /** cortes marcados que ela pode substituir */
  trocarPor: { id: string; rotulo: string }[]
  aoTrocar: (alvo: string) => void
  aoAdicionar: () => void
  ocupado?: boolean
  selecionado?: boolean
}) {
  const [menu, setMenu] = useState<{ left: number; top?: number; bottom?: number } | null>(null)
  const ref = useFora<HTMLDivElement>(!!menu, () => setMenu(null))
  useEffect(() => {
    if (!menu) return
    const fechar = () => setMenu(null)
    window.addEventListener('scroll', fechar, true)
    window.addEventListener('resize', fechar)
    return () => { window.removeEventListener('scroll', fechar, true); window.removeEventListener('resize', fechar) }
  }, [menu])
  return (
    <li className={cx('flex gap-3 px-3 py-2.5', selecionado && 'bg-painel2/60')}>
      <Miniatura src={miniatura} vertical className="h-12 w-[27px] shrink-0 rounded-md" />
      <div className="min-w-0 flex-1">
      <div className="flex items-start gap-2.5">
        <span className="min-w-0 flex-1">
          <span className="block truncate text-[14px] font-medium leading-5 text-texto" title={c.titulo_gancho}>{c.titulo_gancho}</span>
          <span className="num block truncate text-[12px] leading-[18px] text-texto3" title={motivo}>
            {c.parte && <span className="mr-1 inline-flex items-center gap-0.5 font-medium text-info"><Split className="h-3 w-3" aria-hidden />Parte {c.parte.n}/{c.parte.de} ·</span>}
            {duracaoLonga(c.duracao_estimada)}{motivo ? ` · ${motivo}` : ''}
          </span>
          {c.marcado_pelo_criador && <SeloMarcado m={c.marcado_pelo_criador} className="mt-1" />}
          {c.exige_consentimento && (
            <span className="mt-1 flex items-start gap-1.5 text-[12px] font-medium leading-[18px] text-atencao">
              <ShieldAlert className="mt-px h-3.5 w-3.5 shrink-0" aria-hidden />Envolve a vida de outra pessoa (salário etc.): só use com autorização dela.
            </span>
          )}
        </span>
        <NotaPalavra nota={c.forca} className="shrink-0" />
      </div>
      <span className="-ml-2.5 mt-1 flex flex-wrap items-center gap-1">
        <Botao tam="sm" variante="fantasma" icone={Play} onClick={aoPrevia} title="Toca este trecho no player da esquerda">Prévia rápida</Botao>
        <div ref={ref} className="relative">
          <Botao tam="sm" variante="fantasma" icone={Replace} aria-expanded={!!menu} disabled={ocupado || !trocarPor.length}
            title={trocarPor.length ? 'Entra no lugar de um dos cortes marcados (que vira reserva)' : 'Nenhum corte marcado para trocar'}
            onClick={(e) => {
              const r = e.currentTarget.getBoundingClientRect()
              const altura = 60 + trocarPor.length * 38
              setMenu((m) => m ? null : (window.innerHeight - r.bottom < altura + 90
                ? { left: r.left, bottom: window.innerHeight - r.top + 6 }
                : { left: r.left, top: r.bottom + 6 }))
            }}>Usar no lugar de…</Botao>
          {menu && createPortal(
            <div className="fixed z-[55] w-[320px] animate-entra rounded-xl border border-linha2 bg-painel p-1.5 shadow-flutua" role="menu"
              style={menu} onMouseDown={(e) => e.nativeEvent.stopPropagation()}>
              <div className="px-2.5 pb-1.5 pt-1 text-[12px] text-texto3">Trocar este corte por esta ideia:</div>
              {trocarPor.map((o) => (
                <button key={o.id} type="button" role="menuitem" onClick={() => { setMenu(null); aoTrocar(o.id) }}
                  className="block w-full truncate rounded-lg px-2.5 py-2 text-left text-[13px] text-texto hover:bg-painel2">{o.rotulo}</button>
              ))}
            </div>, document.body,
          )}
        </div>
        <Botao tam="sm" variante="fantasma" icone={Plus} carregando={ocupado} onClick={aoAdicionar} title="Entra no lote sem tirar nenhum (os horários são redistribuídos)">Adicionar</Botao>
      </span>
      </div>
    </li>
  )
}

/** "Você marcou aqui · 14:32": o momento que ele marcou na hora (HiLight da GoPro ou "marca essa" falado). */
export function SeloMarcado({ m, className }: { m: NonNullable<Corte['marcado_pelo_criador']>; className?: string }) {
  const como = m.tipo === 'falado' ? 'Você falou “marca essa”' : 'Você apertou o HiLight da GoPro'
  return (
    <span className={cx('inline-flex h-[22px] w-fit items-center gap-1 rounded-md border border-info/30 bg-info/10 px-1.5 text-[12px] font-medium text-info', className)}
      title={`${como} neste momento. O app dá preferência a ele, mesmo sem IA.`}>
      <Flag className="h-3 w-3 shrink-0" aria-hidden />Você marcou aqui{m.hora ? <span className="num">· {m.hora.replace('h', ':')}</span> : null}
    </span>
  )
}
