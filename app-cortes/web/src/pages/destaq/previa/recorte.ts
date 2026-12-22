// Que parte da filmagem aparece no quadro do projeto. A mesma conta do motor (base.py, _vista_livre): a imagem movida à mão
// mostra aqui, sobre o original, o que vai sair no vídeo pronto.
import type { ParteEnquadro, Projeto, VideoProj } from '../../../api/tiposDestaq.ts'

/** canto e tamanho, em fração (0 a 1) da filmagem */
export interface Recorte { x: number; y: number; w: number; h: number }
export interface Livre { x_pct: number; y_pct: number; escala: number }
type Filme = Pick<VideoProj, 'w' | 'h'>
export const ESCALA_MAX = 4
export const MEIO: Livre = { x_pct: 50, y_pct: 50, escala: 1 }
const prender = (v: number, a: number, b: number) => Math.min(Math.max(v, a), b)
export const formatoDaFilmagem = (v?: Filme) => (v && v.w > 0 && v.h > 0 ? v.w / v.h : 0)

/** `escala` 1 = o maior recorte que cabe no formato. O centro anda até a borda da filmagem, nunca além. */
export function recorteLivre(v: Filme | undefined, vertical: boolean, l: Livre = MEIO): Recorte {
  const ar = formatoDaFilmagem(v), quadro = vertical ? 9 / 16 : 16 / 9
  if (!ar) return { x: 0, y: 0, w: 1, h: 1 }
  const e = prender(l.escala, 1, ESCALA_MAX), w = Math.min(1, quadro / ar) / e, h = Math.min(1, ar / quadro) / e
  return { x: prender(l.x_pct / 100 - w / 2, 0, 1 - w), y: prender(l.y_pct / 100 - h / 2, 0, 1 - h), w, h }
}
/** o centro dito de outro jeito: sem a sobra que a borda da filmagem não deixa usar */
export function centroDe(v: Filme | undefined, vertical: boolean, l: Livre): Livre {
  const r = recorteLivre(v, vertical, l), r2 = (x: number) => Math.round(x * 100) / 100
  return { x_pct: r2((r.x + r.w / 2) * 100), y_pct: r2((r.y + r.h / 2) * 100), escala: r2(prender(l.escala, 1, ESCALA_MAX)) }
}
type Onde = Pick<Projeto, 'enquadramento' | 'videos' | 'formato'>
export const parteEm = (p: Pick<Projeto, 'enquadramento'>, video: string, s: number): ParteEnquadro | undefined =>
  p.enquadramento[video]?.partes?.find((q) => s >= q.inicio - 1e-3 && s < q.fim)
export const livreDe = (q?: ParteEnquadro): Livre | null => (q?.modo === 'livre' ? { x_pct: q.x_pct ?? 50, y_pct: q.y_pct ?? 50, escala: q.escala ?? 1 } : null)
/** O recorte com que a tela mostra o original neste ponto: o da pessoa, ou o meio da filmagem. */
export function recorteEm(p: Onde, video: string, s: number): Recorte {
  return recorteLivre(p.videos.find((v) => v.id === video), p.formato === 'vertical', livreDe(parteEm(p, video, s)) ?? MEIO)
}
/** área no quadro do projeto → área na filmagem */
export const naFilmagem = (a: Recorte, r: Recorte): Recorte => ({ x: r.x + a.x * r.w, y: r.y + a.y * r.h, w: a.w * r.w, h: a.h * r.h })
/** área na filmagem → área no quadro do projeto (pode cair fora dele) */
export const noQuadro = (a: Recorte, r: Recorte): Recorte => ({ x: (a.x - r.x) / r.w, y: (a.y - r.y) / r.h, w: a.w / r.w, h: a.h / r.h })
/** Uma imagem da filmagem inteira, posta de modo que só o recorte caia dentro do quadro. */
export const lugarDaFilmagem = (r: Recorte) => ({ left: `${(-r.x / r.w) * 100}%`, top: `${(-r.y / r.h) * 100}%`, width: `${100 / r.w}%`, height: `${100 / r.h}%` })
