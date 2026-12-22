// "Escolher o ponto": com o zoom escolhido, a pessoa toca na imagem e ele passa a crescer para lá.
import { useCallback, useEffect, useRef, useState } from 'react'
import { X } from 'lucide-react'
import type { Item } from '../../../api/tiposDestaq'
import { useToast } from '../../../components/Toast'
import { Botao } from '../../../components/ui'
import { janelaDoItem } from '../../../lib/destaq/edl.ts'
import { ANCORA_Y } from '../../../lib/destaq/efeitosNumeros.ts'
import { useEditor } from '../editor'
import { BarraMarcar } from './BarraMarcar'
import { TECLAS, prender, useTeclasPresas } from './presa'

/** Quem pede dispara 'destaq:mirar-zoom' (`detail.id` = o zoom; sem ele, o escolhido ou o último que entrou). */
export function useMirar() {
  const ed = useEditor()
  const toast = useToast()
  const [id, setId] = useState<string | null>(null)
  const agora = useRef(ed)
  agora.current = ed
  useEffect(() => {
    const f = (e: Event) => {
      const x = agora.current, { relogio, projeto, edl, itemEscolhido: sel } = x, zooms = projeto.itens.filter((i) => i.tipo === 'zoom'), pedido = (e as CustomEvent<{ id?: string } | null>).detail?.id
      relogio.pausar()
      if (x.momento) x.fecharMomento()
      const i = pedido ? zooms.find((z) => z.id === pedido) : sel?.tipo === 'zoom' ? sel : zooms[zooms.length - 1], j = i && janelaDoItem(edl, i)
      if (!i || !j) { toast.erro('Ponha um zoom no vídeo primeiro. Depois escolha o ponto dele.'); return }
      if (relogio.t < j[0] || relogio.t >= j[1]) relogio.ir((j[0] + j[1]) / 2)
      setId(i.id)
    }
    window.addEventListener('destaq:mirar-zoom', f)
    return () => window.removeEventListener('destaq:mirar-zoom', f)
  }, [toast])
  // o zoom que acabou de nascer troca de id quando o app responde
  useEffect(() => ed.controle.aoTrocarIds((m) => setId((x) => (x && m[x]) || x)), [ed.controle])
  const fechar = useCallback(() => setId(null), [])
  return { item: ed.projeto.itens.find((i) => i.id === id) ?? null, fechar }
}

export function MirarZoom({ item, fechar, barra }: { item: Item; fechar: () => void; barra: HTMLElement | null }) {
  const { mandar, largura, edl, relogio } = useEditor()
  const mirado = item.x_pct !== undefined || item.y_pct !== undefined
  const [m, setM] = useState({ x: item.x_pct ?? 50, y: item.y_pct ?? 100 * ANCORA_Y })
  const fundo = useRef<HTMLDivElement>(null), alvo = useRef<HTMLDivElement>(null)
  useTeclasPresas(fundo, alvo, fechar)
  const escolher = (x: number, y: number) => {
    const r1 = (v: number) => Math.round(prender(v, 0, 100) * 10) / 10
    if (r1(x) !== item.x_pct || r1(y) !== item.y_pct) mandar([{ op: 'efeito.mudar', id: item.id, x_pct: r1(x), y_pct: r1(y) }])
    fechar()
    // com o zoom já aberto, a pessoa vê na hora para onde ele foi
    const j = janelaDoItem(edl, item)
    if (j) relogio.ir((j[0] + j[1]) / 2)
  }
  const ponto = (e: React.PointerEvent) => { const r = fundo.current!.getBoundingClientRect(); return { x: prender(((e.clientX - r.left) / r.width) * 100, 0, 100), y: prender(((e.clientY - r.top) / r.height) * 100, 0, 100) } }
  return (
    <>
      <div ref={fundo} className="dc-marcar" data-mirar={item.id} onClick={(e) => e.stopPropagation()}
        onPointerDown={(e) => { if (e.button !== 0) return; e.preventDefault(); e.currentTarget.setPointerCapture(e.pointerId); setM(ponto(e)) }}
        onPointerMove={(e) => { if (e.currentTarget.hasPointerCapture(e.pointerId)) setM(ponto(e)) }}
        onPointerUp={(e) => { if (e.currentTarget.hasPointerCapture(e.pointerId)) { const q = ponto(e); escolher(q.x, q.y) } }}>
        <div ref={alvo} className="dc-mira" tabIndex={0} role="group" style={{ left: `${m.x}%`, top: `${m.y}%` }}
          aria-label="Ponto do zoom. As setas mudam de lugar, Enter escolhe, Esc desiste"
          onKeyDown={(e) => {
            e.stopPropagation()
            const d = TECLAS[e.key], p = e.shiftKey ? 5 : 1
            if (e.key === 'Enter') escolher(m.x, m.y)
            else if (d) setM((q) => ({ x: prender(q.x + d[0] * p, 0, 100), y: prender(q.y + d[1] * p, 0, 100) }))
            else return
            e.preventDefault()
          }} />
      </div>
      <BarraMarcar onde={barra} frase={`${largura === 'celular' ? 'Toque' : 'Clique'} no ponto da imagem para onde o zoom vai.`}>
        {mirado && <Botao tam="sm" onClick={() => escolher(50, 100 * ANCORA_Y)}>Voltar ao meio</Botao>}
        <Botao tam="sm" icone={X} onClick={fechar}>Desistir</Botao>
      </BarraMarcar>
    </>
  )
}
