// O borrão posto à mão, por cima do vídeo, no tempo dele. A base leve não traz este borrão (a pessoa mexe nele a toda hora):
// quem desenha na prévia é a tela, com a área que o app devolveu em `quadro`. O desfoque de verdade é o do vídeo pronto.
import { memo, useEffect, useMemo, useRef } from 'react'
import type { Desfoque, Projeto } from '../../../api/tiposDestaq'
import { useEditor } from '../editor'
import { nomeDesfoque } from '../nomes'
import type { PlayerEditor } from './usePlayer'

type Area = NonNullable<Desfoque['quadro']>
/** Sem `quadro`, x, y, w e h são do vídeo de origem: só servem aqui se ele tem o mesmo formato do projeto (nada foi recortado). */
export function areaNaTela(d: Desfoque, p: Pick<Projeto, 'videos' | 'formato'>): Area | null {
  if (d.quadro) return d.quadro
  const v = p.videos.find((x) => x.id === d.video), ar = p.formato === 'vertical' ? 9 / 16 : 16 / 9
  return v && v.h > 0 && Math.abs(v.w / v.h / ar - 1) < 0.03 ? { x: d.x, y: d.y, w: d.w, h: d.h } : null
}

export const CamadaDesfoque = memo(function CamadaDesfoque({ p }: { p: PlayerEditor }) {
  const { projeto, selecao, escolher, mandar, relogio, largura, abrirLinha } = useEditor()
  const { desfoques, videos, formato } = projeto
  const lista = useMemo(() => desfoques.flatMap((d) => { const a = areaNaTela(d, { videos, formato }); return a ? [{ d, a }] : [] }), [desfoques, videos, formato])
  const els = useRef(new Map<string, HTMLElement>())
  const { aoQuadro, player } = p
  useEffect(() => aoQuadro(() => {
    const pl = player.current, video = pl?.atual?.origem, s = pl?.origem ?? 0
    for (const { d } of lista) {
      const el = els.current.get(d.id), v = video === d.video && s >= d.inicio - 0.001 && s < d.fim ? '' : 'none'
      if (el && el.style.display !== v) el.style.display = v
    }
  }), [aoQuadro, player, lista])
  const escolhido = selecao?.tipo === 'desfoque' ? selecao.id : null
  const abrir = (id: string) => { relogio.pausar(); escolher({ tipo: 'desfoque', id }); if (largura === 'celular') abrirLinha(false) }
  return (
    <>
      {lista.map(({ d, a }) => (
        <div key={d.id} ref={(el) => { if (el) els.current.set(d.id, el); else els.current.delete(d.id) }} data-borrao={d.id} className="dc-borrao"
          role="button" tabIndex={0} aria-pressed={escolhido === d.id} aria-label={`${nomeDesfoque(d)}. Enter escolhe, Delete apaga`} data-escolhido={escolhido === d.id || undefined}
          style={{ left: `${a.x * 100}%`, top: `${a.y * 100}%`, width: `${a.w * 100}%`, height: `${a.h * 100}%`, display: 'none' }}
          onMouseDown={(e) => e.preventDefault()} onClick={(e) => { e.stopPropagation(); abrir(d.id) }}
          onKeyDown={(e) => {
            if (e.key === 'Enter') abrir(d.id)
            else if (e.key === 'Delete' || e.key === 'Backspace') { mandar([{ op: 'desfoque.apagar', id: d.id }]); if (escolhido === d.id) escolher(null) }
            else return
            e.preventDefault(); e.stopPropagation()
          }} />
      ))}
    </>
  )
})
