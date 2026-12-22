// O borrão posto à mão, por cima do vídeo, no tempo dele. A base leve não traz este borrão (a pessoa mexe nele a toda hora):
// quem desenha na prévia é a tela, com a área que o app devolveu em `quadros`. O desfoque de verdade é o do vídeo pronto.
import { memo, useEffect, useMemo, useRef } from 'react'
import type { Desfoque, Projeto } from '../../../api/tiposDestaq'
import { useEditor } from '../editor'
import { nomeDesfoque } from '../nomes'
import { aCoisa } from './alvo'
import { fonteEm } from './pedacos.ts'
import { noQuadro, recorteEm } from './recorte.ts'
import type { PlayerEditor } from './usePlayer'

type Area = Pick<Desfoque, 'x' | 'y' | 'w' | 'h'>
/** Onde o borrão que anda está neste instante: entre um ponto e o seguinte, no meio do caminho. */
function areaEm(qs: NonNullable<Desfoque['quadros']>, s: number): Area {
  const k = qs.findIndex((q) => q[0] > s), a = qs[k < 0 ? qs.length - 1 : Math.max(0, k - 1)], b = k < 0 ? a : qs[k]
  const f = b[0] > a[0] ? Math.min(1, Math.max(0, (s - a[0]) / (b[0] - a[0]))) : 0, em = (n: 1 | 2 | 3 | 4) => a[n] + (b[n] - a[n]) * f
  return { x: em(1), y: em(2), w: em(3), h: em(4) }
}
const lugar = (a: Area) => ({ left: `${a.x * 100}%`, top: `${a.y * 100}%`, width: `${a.w * 100}%`, height: `${a.h * 100}%` })
/** Sem `quadros` (o app ainda não respondeu), x, y, w e h são do vídeo de origem: só servem aqui se ele tem o mesmo formato do projeto (nada foi recortado). */
export function areaNaTela(d: Desfoque, p: Pick<Projeto, 'videos' | 'formato'>, s = d.inicio): Area | null {
  if (d.quadros?.length) return areaEm(d.quadros, s)
  const v = p.videos.find((x) => x.id === d.video), ar = p.formato === 'vertical' ? 9 / 16 : 16 / 9
  return v && v.h > 0 && Math.abs(v.w / v.h / ar - 1) < 0.03 ? { x: d.x, y: d.y, w: d.w, h: d.h } : null
}

/** Sobre o original, o recorte é o da tela (e não o que o app usou em `quadros`): a caixa marcada fica onde foi marcada, e o
 *  caminho achado entra como diferença. */
function areaNoOriginal(d: Desfoque, p: Pick<Projeto, 'videos' | 'formato' | 'enquadramento'>, s: number): Area {
  const s0 = d.s ?? d.inicio, a = noQuadro(d, recorteEm(p, d.video, s))
  if (!d.quadros || d.quadros.length < 2) return a
  const q = areaEm(d.quadros, s), q0 = areaEm(d.quadros, s0), k = q0.w > 0 ? a.w / q0.w : 1, kh = q0.h > 0 ? a.h / q0.h : 1
  return { x: a.x + (q.x - q0.x) * k, y: a.y + (q.y - q0.y) * kh, w: q.w * k, h: q.h * kh }
}

export const CamadaDesfoque = memo(function CamadaDesfoque({ p }: { p: PlayerEditor }) {
  const { projeto, selecao, escolher, mandar, relogio, largura, abrirLinha } = useEditor()
  const { desfoques, videos, formato, enquadramento } = projeto
  const lugares = useMemo(() => ({ videos, formato, enquadramento }), [videos, formato, enquadramento])
  const els = useRef(new Map<string, HTMLElement>())
  const { aoQuadro, player, fontes } = p
  useEffect(() => aoQuadro(() => {
    const pl = player.current, video = pl?.atual?.origem, s = pl?.origem ?? 0
    for (const d of desfoques) {
      const el = els.current.get(d.id)
      if (!el) continue
      const vale = video === d.video && s >= d.inicio - 0.001 && s < d.fim
      const a = !vale ? null : fonteEm(fontes[d.video], s)?.fonte === 'base' ? areaNaTela(d, lugares, s) : areaNoOriginal(d, lugares, s)
      const v = a ? '' : 'none'
      if (el.style.display !== v) el.style.display = v
      if (a) Object.assign(el.style, lugar(a))
    }
  }), [aoQuadro, player, desfoques, lugares, fontes])
  const escolhido = selecao?.tipo === 'desfoque' ? selecao.id : null
  const abrir = (id: string) => { relogio.pausar(); escolher({ tipo: 'desfoque', id }); if (largura === 'celular') abrirLinha(false) }
  return (
    <>
      {desfoques.map((d) => (
        <div key={d.id} ref={(el) => { if (el) els.current.set(d.id, el); else els.current.delete(d.id) }} data-borrao={d.id} className="dc-borrao"
          role="button" tabIndex={0} aria-pressed={escolhido === d.id} aria-label={`${nomeDesfoque(d)}${d.estado === 'seguindo' ? `, seguindo ${aCoisa(d.motivo)}` : ''}. Enter escolhe, Delete apaga`} data-escolhido={escolhido === d.id || undefined}
          data-estado={d.estado} style={{ display: 'none' }}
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
