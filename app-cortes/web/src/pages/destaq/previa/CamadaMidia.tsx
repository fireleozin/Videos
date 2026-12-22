// Memes e emojis por cima do vídeo. Só existem na página os que estão perto da agulha.
import { memo, useEffect, useMemo, useRef, useState } from 'react'
import { Download } from 'lucide-react'
import { janelaDoItem } from '../../../lib/destaq/edl.ts'
import type { Item } from '../../../api/tiposDestaq'
import { useEditor } from '../editor'
import type { ArquivoItem } from './acervoPrevia'
import { lugarDaMidia, misturaDe } from './lugar.ts'
import type { PlayerEditor } from './usePlayer'

interface Marcada { i: Item; de: number; ate: number; url: string | null }
const ANTES = 2      // s: já abre o arquivo

export const CamadaMidia = memo(function CamadaMidia({ p, arquivos }: { p: PlayerEditor; arquivos: Map<string, ArquivoItem> }) {
  const { edl, projeto, largura } = useEditor()
  const vertical = projeto.formato === 'vertical'
  const lista = useMemo(() => projeto.itens.flatMap((i): Marcada[] => {
    // a animação do app (seta, contador) já vem desenhada junto com a legenda
    if (i.tipo !== 'midia' || i.midia === 'som' || i.origem === 'animacao' || !i.ligado) return []
    const j = janelaDoItem(edl, i)
    return j ? [{ i, de: j[0], ate: j[1], url: arquivos.get(i.id)?.url ?? null }] : []
  }), [edl, projeto.itens, arquivos])
  const [perto, setPerto] = useState('')
  const dentro = useRef(new Map<string, HTMLDivElement>())
  const { aoQuadro } = p
  useEffect(() => aoQuadro((t) => {
    const vivos: string[] = []
    for (const m of lista) {
      if (t < m.de - ANTES || t > m.ate + 0.3) continue
      vivos.push(m.i.id)
      const el = dentro.current.get(m.i.id)
      if (!el) continue
      const aparece = t >= m.de - 0.001 && t < m.ate
      if ((el.style.visibility === 'visible') !== aparece) el.style.visibility = aparece ? 'visible' : 'hidden'
      const v = el.querySelector('video')
      if (v && v.readyState > 0) {
        const s = (m.i.comeco ?? 0) + Math.max(0, t - m.de), alvo = v.duration > 0.2 ? s % v.duration : s
        const andar = aparece && !!p.player.current?.tocando
        if (Math.abs(v.currentTime - alvo) > (andar ? 0.25 : 0.05) && !v.seeking) v.currentTime = alvo
        if (andar && v.paused) v.play().catch(() => undefined)
        if (!andar && !v.paused) v.pause()
      }
    }
    const chave = vivos.join('|')
    setPerto((x) => (x === chave ? x : chave))
  }), [aoQuadro, lista, perto, p.player])
  // parou: os vídeos dos memes param junto
  const { relogio } = useEditor()
  useEffect(() => relogio.assinarEstado((v) => { if (!v) dentro.current.forEach((el) => el.querySelector('video')?.pause()) }), [relogio])

  const ids = perto.split('|')
  return (
    <div className="dc-camada">
      {lista.filter((m) => ids.includes(m.i.id)).map((m) => {
        const l = lugarDaMidia(m.i, vertical), mistura = misturaDe(m.i), cheia = !!m.i.tela_cheia && !!m.url
        if (m.url && mistura === null) return (
          <div key={m.i.id} data-midia={m.i.id} className="dc-midia" data-cheia style={{ visibility: 'hidden' }} ref={(el) => { if (el) dentro.current.set(m.i.id, el); else dentro.current.delete(m.i.id) }}>
            <span className="dc-so-no-pronto">{m.i.nome || 'Efeito'}: veja em "{largura === 'celular' ? 'Conferir' : 'Ver este momento'}"</span>
          </div>
        )
        return (
          <div key={m.i.id} data-midia={m.i.id} className="dc-midia" data-cheia={cheia || undefined} ref={(el) => { if (el) dentro.current.set(m.i.id, el); else dentro.current.delete(m.i.id) }}
            style={{ ...(cheia ? {} : { left: `${l.x}%`, top: `${l.y}%`, width: m.url ? `${l.larg}%` : `${Math.min(l.larg, 40)}%` }), mixBlendMode: m.url ? mistura! : 'normal', visibility: 'hidden' }}>
            {!m.url
              ? <div className="flex aspect-square w-full flex-col items-center justify-center gap-[2cqw] rounded-lg border border-dashed border-white/70 bg-black/55 text-center text-[max(10px,3.4cqw)] leading-tight text-white"><Download className="h-[18%] w-[18%]" aria-hidden />{m.i.estado === 'esperando' ? 'Baixando' : m.i.estado === 'erro' ? 'Não baixou' : m.i.nome || 'Meme'}</div>
              : m.i.midia === 'video' ? <video src={m.url} muted playsInline preload="auto" tabIndex={-1} aria-hidden /> : <img src={m.url} alt="" draggable={false} />}
          </div>
        )
      })}
    </div>
  )
})
