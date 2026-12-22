// Zoom, tremor, congelar, transição, raiva e "To be continued" aproximados em CSS, com os números do motor
// (lib/destaq/efeitosNumeros.ts). Rodam no tempo MONTADO, antes da legenda, como lá.
import type { Intensidade, Item } from '../../../api/tiposDestaq.ts'
import { janelaMontada } from '../../../lib/destaq/edl.ts'
import type { Edl } from '../../../lib/destaq/edl.ts'
import {
  ANCORA_Y, ANCORA_Y_TREMENDO, CONGELAR_CLARAO, CONGELAR_CLARAO_S, CONGELAR_ZOOM, CONTINUA, CONTINUA_COR, RAIVA_COR, TRANSICAO, TREMOR, TREMOR_FOLGA, TREMOR_HZ_X, TREMOR_HZ_Y, TREMOR_MORRE,
  ZOOM, ZOOM_ENTRADA, ZOOM_ENTRADA_FICA, ZOOM_SAIDA,
} from '../../../lib/destaq/efeitosNumeros.ts'

export interface EfeitoVivo { id: string; tipo: Item['tipo']; de: number; ate: number; forca: Intensidade; estilo: string; fica: boolean; lento: boolean; /** o ponto para onde o zoom vai, em fração do quadro (null = o de sempre) */ mira?: [number, number] | null; /** a imagem parada já é um pedaço da montagem */ parou: boolean; texto: string }
export interface Quadro {
  /** `x` e `y` em % do lado menor do quadro (cqmin) */
  escala: number; x: number; y: number; filtro: string
  /** o zoom cresce em volta deste ponto (0 a 1 da altura e da largura) */
  ancora: number; ancoraX: number
  /** branco (+) ou preto (-) por cima, de -1 a 1 */
  clarao: number
  vermelho: number
  /** id do congelar que segura a imagem agora */
  segura: string | null
  /** o letreiro: quanto falta para ele chegar ao lugar (1 = fora, à direita; 0 = no lugar) */
  continua: { texto: string; falta: number } | null
}
export const PARADO: Quadro = { escala: 1, x: 0, y: 0, filtro: '', ancora: ANCORA_Y, ancoraX: 0.5, clarao: 0, vermelho: 0, segura: null, continua: null }

const TIPOS = new Set(['zoom', 'tremor', 'congelar', 'transicao', 'raiva', 'continua'])
export function efeitosDoProjeto(e: Edl, itens: Item[]): EfeitoVivo[] {
  const out: EfeitoVivo[] = []
  for (const i of itens) {
    // o congelar que põe tempo a mais é só um pedaço parado da montagem: não tem zoom nem clarão
    if (!i.ligado || !TIPOS.has(i.tipo) || (i.tipo === 'congelar' && i.acrescenta)) continue
    const j = janelaMontada(e, i)
    if (!j) continue
    out.push({ id: i.id, tipo: i.tipo, de: j[0], ate: j[1], forca: i.intensidade && i.intensidade in ZOOM ? i.intensidade : 'media', estilo: String((i as { estilo?: string }).estilo ?? 'flash'), fica: !!i.fica, lento: i.zoom_lento !== false,
      mira: i.tipo === 'zoom' && (i.x_pct !== undefined || i.y_pct !== undefined) ? [prender((i.x_pct ?? 50) / 100), prender((i.y_pct ?? 100 * ANCORA_Y) / 100)] : null,
      parou: i.tipo === 'continua' && i.acrescenta !== false, texto: i.texto || 'To be continued' })
  }
  return out.sort((a, b) => a.de - b.de)
}

const prender = (x: number) => Math.min(Math.max(x, 0), 1)
const suave = (x: number) => x * x * (3 - 2 * x)
/** px num quadro com 1080 no lado menor → cqmin */
const lado = (px: number) => px / 10.8
/** quanto o zoom soma: chega rápido e assenta; na saída, volta suave */
function zoomEm(t: number, d: number, forca: Intensidade, fica: boolean): number {
  if (t < 0 || t >= d) return 0
  const sobe = Math.min((fica ? ZOOM_ENTRADA_FICA : ZOOM_ENTRADA)[forca], d / 3), desce = Math.min(ZOOM_SAIDA, d / 3)
  return ZOOM[forca] * (1 - (1 - prender(t / sobe)) ** 2 - (fica ? 0 : suave(prender((t - d + desce) / desce))))
}

export function quadroEm(es: EfeitoVivo[], m: number): Quadro {
  if (!es.length) return PARADO
  const q: Quadro = { ...PARADO }
  const filtros: string[] = [], mirado = es.some((e) => e.mira)
  let folga = 0      // o que o tremor soma para não aparecer a borda
  const tremer = (t: number, d: number, px: number) => {
    const f = lado(px) * (1 - TREMOR_MORRE * (t / d))
    q.x -= f * Math.sin(2 * Math.PI * t * TREMOR_HZ_X); q.y -= f * Math.cos(2 * Math.PI * t * TREMOR_HZ_Y)
    folga += (TREMOR_FOLGA * px) / 1080
    q.escala += (TREMOR_FOLGA * px) / 1080
  }
  for (const e of es) {
    if (e.de > m + 0.3) break
    const t = m - e.de, d = e.ate - e.de
    if (e.tipo === 'transicao') {
      const a = Math.abs(t), { flash, preto, desfoque, glitch, zoom } = TRANSICAO
      if (e.estilo === 'flash') q.clarao += flash.brilho * Math.max(0, 1 - a / flash.s)
      else if (e.estilo === 'preto') q.clarao += preto.brilho * Math.max(0, 1 - a / preto.s)
      else if (e.estilo === 'desfoque') { if (a <= desfoque.s) filtros.push(`blur(${lado(desfoque.px).toFixed(2)}cqmin)`) }
      else if (e.estilo === 'glitch') { if (t >= -glitch.antes && t <= glitch.depois) { q.x += lado(glitch.px) * Math.sign(Math.sin(m * 90)); filtros.push('saturate(1.8) hue-rotate(18deg)') } }
      else q.escala += zoomEm(t + zoom.antes, zoom.antes + zoom.depois, 'media', false)
      continue
    }
    if (t < 0 || m >= e.ate) continue
    if (e.tipo === 'zoom') {
      q.escala += zoomEm(t, d, e.forca, e.fica)
      ;[q.ancoraX, q.ancora] = e.mira ?? [0.5, ANCORA_Y]      // dois ao mesmo tempo: vale a mira do que começou depois
    }
    else if (e.tipo === 'tremor') tremer(t, d, TREMOR[e.forca])
    else if (e.tipo === 'congelar') {
      q.segura = e.id
      if (e.lento) q.escala += CONGELAR_ZOOM * (t / d)
      q.clarao += CONGELAR_CLARAO * Math.max(0, 1 - t / CONGELAR_CLARAO_S)
    } else if (e.tipo === 'raiva') { tremer(t, d, TREMOR.media); q.vermelho = RAIVA_COR; filtros.push(`grayscale(${RAIVA_COR}) brightness(1.3)`) }
    else if (e.tipo === 'continua') {
      if (!e.parou) q.segura = e.id
      q.continua = { texto: e.texto, falta: (1 - prender(t / Math.min(CONTINUA.entrada, d / 3))) ** 3 }
      filtros.push(`sepia(${CONTINUA_COR}) brightness(.8)`)
    }
  }
  // a folga do tremor é igual dos dois lados; sem mira nenhuma no vídeo, o motor passa tudo para o meio
  if (folga && !mirado) q.ancora = ANCORA_Y_TREMENDO
  else if (folga) { const z = Math.max(q.escala - 1, 1e-6), meio = (v: number) => ((z - folga) * v + folga * 0.5) / z; q.ancora = meio(q.ancora); q.ancoraX = meio(q.ancoraX) }
  q.filtro = filtros.join(' ')
  q.clarao = Math.max(-1, Math.min(1, q.clarao))
  return q
}
