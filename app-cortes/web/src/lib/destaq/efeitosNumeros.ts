// Os números dos efeitos no vídeo pronto, copiados de cortes_app/destaq/efeitos_projeto.py (motor). A prévia desenha em CSS com
// estes mesmos valores; mudou lá, muda aqui. Tempos em segundos do MONTADO; px num quadro com 1080 no lado menor.
import type { Intensidade } from '../../api/tiposDestaq.ts'

type PorForca = Readonly<Record<Intensidade, number>>
/** quanto a imagem cresce (0,07 = 7 %) */
export const ZOOM: PorForca = { suave: 0.07, leve: 0.12, media: 0.22, forte: 0.35 }
/** quanto o zoom demora para chegar (no máximo 1/3 da duração dele). Sobe com 1 − (1 − s)² */
export const ZOOM_ENTRADA: PorForca = { suave: 0.7, leve: 0.2, media: 0.12, forte: 0.12 }
/** o mesmo, no zoom que fica (`fica`): chega sem tranco e não volta */
export const ZOOM_ENTRADA_FICA: PorForca = { suave: 0.9, leve: 0.45, media: 0.35, forte: 0.35 }
/** volta do zoom que não fica (no máximo 1/3 da duração), com s² (3 − 2s) */
export const ZOOM_SAIDA = 0.3
/** o zoom cresce em volta deste ponto da altura (os olhos); enquanto treme, em volta do meio */
export const ANCORA_Y = 0.4, ANCORA_Y_TREMENDO = 0.5

/** amplitude do tremor em px (a raiva usa a "media") */
export const TREMOR: PorForca = { suave: 4, leve: 7, media: 14, forte: 24 }
/** x = A·sen(2π·13·t)·m, y = A·cos(2π·17·t)·m, com m = 1 − 0,6·t/duração; a imagem cresce 2,7·A/1080 para não aparecer a borda */
export const TREMOR_HZ_X = 13, TREMOR_HZ_Y = 17, TREMOR_MORRE = 0.6, TREMOR_FOLGA = 2.7

/** imagem parada: aproxima isto, em linha reta, do começo ao fim (se `zoom_lento`), com um clarão de foto no começo */
export const CONGELAR_ZOOM = 0.06, CONGELAR_CLARAO = 0.45, CONGELAR_CLARAO_S = 0.14

/** Transição, em volta do instante da emenda. Clarão e preto caem em linha reta até sumir em `s`. */
export const TRANSICAO = {
  flash: { brilho: 0.85, s: 0.14 },
  preto: { brilho: -0.9, s: 0.2 },
  desfoque: { px: 14, s: 0.12 },
  glitch: { px: 14, antes: 0.1, depois: 0.14, ruido: 28 },
  /** é um zoom "media" que não fica, deste ponto a este */
  zoom: { antes: 0.05, depois: 0.45 },
} as const

/** Letreiro "To be continued": largura e lugar (fração do quadro; `y` é o centro) e o tempo para entrar da direita, com (1 − s)³ */
export const CONTINUA = {
  vertical: { larg: 0.8, x: 0.045, y: 0.665 },
  horizontal: { larg: 0.44, x: 0.04, y: 0.8 },
  entrada: 0.35,
} as const

/** Quanto da cor do efeito cobre a imagem (o resto é a cor de verdade) */
export const RAIVA_COR = 0.82, CONTINUA_COR = 0.95
/** ganho dos sons próprios, em dB */
export const RAIVA_DB = -3, CONTINUA_DB = -5
