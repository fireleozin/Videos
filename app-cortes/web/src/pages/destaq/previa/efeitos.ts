// Zoom, tremor, congelar, transição, raiva e "To be continued" aproximados em CSS, com as mesmas contas do motor
// (editor_render.py). Rodam no tempo MONTADO, antes da legenda, como lá.
import type { Item } from '../../../api/tiposDestaq.ts'
import { janelaMontada } from '../../../lib/destaq/edl.ts'
import type { Edl } from '../../../lib/destaq/edl.ts'

const ZOOM: Record<string, number> = { suave: 0.08, leve: 0.12, media: 0.22, forte: 0.35 }
/** amplitude do tremor em % da largura (7, 14 e 24 px em 1080) */
const TREMOR: Record<string, number> = { suave: 0.4, leve: 0.65, media: 1.3, forte: 2.22 }

export interface EfeitoVivo { id: string; tipo: Item['tipo']; de: number; ate: number; forca: string; estilo: string; fica: boolean; lento: boolean }
export interface Quadro {
  escala: number; x: number; y: number; filtro: string
  /** branco (+) ou preto (-) por cima, de -1 a 1 */
  clarao: number
  vermelho: number
  /** id do congelar que segura a imagem agora */
  segura: string | null
  continua: boolean
}
export const PARADO: Quadro = { escala: 1, x: 0, y: 0, filtro: '', clarao: 0, vermelho: 0, segura: null, continua: false }

const TIPOS = new Set(['zoom', 'tremor', 'congelar', 'transicao', 'raiva', 'continua'])
export function efeitosDoProjeto(e: Edl, itens: Item[]): EfeitoVivo[] {
  const out: EfeitoVivo[] = []
  for (const i of itens) {
    if (!i.ligado || !TIPOS.has(i.tipo)) continue
    let j = janelaMontada(e, i)
    // o congelar que põe tempo a mais é um pedaço parado da montagem: a janela dele é esse pedaço
    if (i.tipo === 'congelar' && i.acrescenta) {
      const m = e.montagem.find((x) => x.parado && x.video === i.video && Math.abs(x.ini - i.inicio) < 0.05)
      j = m ? [m.em, m.em + m.parado!] : null
    }
    if (!j) continue
    out.push({ id: i.id, tipo: i.tipo, de: j[0], ate: j[1], forca: i.intensidade ?? 'media', estilo: String((i as { estilo?: string }).estilo ?? 'flash'), fica: !!i.fica, lento: i.zoom_lento !== false })
  }
  return out.sort((a, b) => a.de - b.de)
}

const prender = (x: number) => Math.min(Math.max(x, 0), 1)
const suave = (x: number) => x * x * (3 - 2 * x)

export function quadroEm(es: EfeitoVivo[], m: number): Quadro {
  if (!es.length) return PARADO
  const q: Quadro = { ...PARADO }
  const filtros: string[] = []
  const tremer = (e: EfeitoVivo, amp: number) => {
    const t = m - e.de, f = amp * (1 - 0.6 * (t / (e.ate - e.de)))
    q.x += f * Math.sin(2 * Math.PI * t * 13); q.y += f * Math.cos(2 * Math.PI * t * 17)
    q.escala *= 1 + amp * 0.026
  }
  for (const e of es) {
    if (e.de > m + 0.3) break
    const t = m - e.de, d = e.ate - e.de
    if (e.tipo === 'transicao') {
      const a = Math.abs(t)
      if (e.estilo === 'flash') q.clarao += 0.85 * Math.max(0, 1 - a / 0.14)
      else if (e.estilo === 'preto') q.clarao -= 0.9 * Math.max(0, 1 - a / 0.2)
      else if (e.estilo === 'desfoque') { if (a < 0.12) filtros.push('blur(1.3cqw)') }
      else if (e.estilo === 'glitch') { if (t > -0.1 && t < 0.14) { q.x += 1.3 * Math.sign(Math.sin(m * 90)); filtros.push('saturate(1.8) hue-rotate(18deg)') } }
      else if (t > -0.05 && t < 0.4) { const s = prender((t + 0.05) / 0.1); q.escala *= 1 + 0.18 * (1 - (1 - s) ** 2 - suave(prender((t - 0.1) / 0.3))) }
      continue
    }
    if (t < 0 || m >= e.ate) continue
    if (e.tipo === 'zoom') {
      const sobe = Math.min(0.12, d / 3), desce = e.fica ? 0.0001 : Math.min(0.3, d / 3)
      const s1 = prender(t / sobe), s2 = e.fica ? 0 : prender((t - d + desce) / desce)
      q.escala *= 1 + (ZOOM[e.forca] ?? 0.22) * (1 - (1 - s1) ** 2 - suave(s2))
    } else if (e.tipo === 'tremor') tremer(e, TREMOR[e.forca] ?? 1.3)
    else if (e.tipo === 'congelar') {
      q.segura = e.id
      if (e.lento) q.escala *= 1 + 0.06 * (t / d)
      q.clarao += 0.45 * Math.max(0, 1 - t / 0.14)
    } else if (e.tipo === 'raiva') { tremer(e, 1.3); q.vermelho = 0.42 * prender(t / 0.15); q.escala *= 1.06 }
    else if (e.tipo === 'continua') { q.segura = e.id; q.continua = true; filtros.push('sepia(.75) contrast(1.1)'); q.escala *= 1 + 0.05 * (t / d) }
  }
  q.filtro = filtros.join(' ')
  q.clarao = Math.max(-1, Math.min(1, q.clarao))
  return q
}
