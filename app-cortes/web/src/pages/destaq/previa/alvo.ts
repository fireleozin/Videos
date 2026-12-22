// As paradas de um borrão: todo lugar em que ele acaba e o vídeo continua, com a placa ou o rosto à mostra. Só aqui se lê
// `paradas` (e o `estado` "perdeu" de um projeto que ainda não as tem).
import { useMemo, useSyncExternalStore } from 'react'
import type { Desfoque, ParadaBorrao, Projeto } from '../../../api/tiposDestaq'
import { finalMaisPerto, paraFinal } from '../../../lib/destaq/edl.ts'
import type { Edl } from '../../../lib/destaq/edl.ts'
import { gravarGuardado, lerGuardado } from '../../../lib/guardado'
import { mmssCurto } from '../nomes'

/** `s`: segundo da origem a partir do qual não há borrão; `t`: o mesmo ponto no vídeo pronto; `chave` serve ao React e à lembrança */
export interface Parada extends ParadaBorrao { d: Desfoque; t: number; chave: string }
const paradasDe = (d: Desfoque): ParadaBorrao[] => (d.estado === 'seguindo' ? [] : d.paradas?.length ? d.paradas : d.estado === 'perdeu' ? [{ s: d.fim, motivo: 'perdeu' }] : [])
export const temSaida = (p: Projeto) => p.desfoques.some((d) => paradasDe(d).some((x) => x.motivo === 'saiu'))
/** o que a pessoa marcou, com o artigo: "A placa" */
export const coisaDe = (motivo: string) => ({ placa: 'A placa', rosto: 'O rosto', tela: 'A tela', documento: 'O documento' } as Record<string, string>)[motivo] ?? 'O que você marcou'
/** no meio da frase: "a placa" */
export const aCoisa = (motivo: string) => { const c = coisaDe(motivo); return c.charAt(0).toLowerCase() + c.slice(1) }
export const fraseDa = (x: Pick<Parada, 'motivo' | 'd'>) => (x.motivo === 'saiu' ? 'Saiu da imagem aqui. Se voltar, marque de novo.' : `Perdi ${aCoisa(x.d.motivo)} aqui. Marque de novo.`)
/** De onde em diante ela aparece: a mesma frase na prévia e em Gerar. Antes da hora e a hora, que se toca */
export const semBorrao = (x: Parada): [string, string] => [`${coisaDe(x.d.motivo)} ${x.motivo === 'saiu' ? 'pode aparecer SEM borrão depois de' : 'fica SEM borrão a partir de'} `, mmssCurto(x.t)]

// ---- "Está certo": o alvo saiu e não volta. É uma resposta da pessoa, lembrada neste navegador
const guarda = (projeto: string) => `destaq-saiu-certo:${projeto}`
const VAZIA: string[] = [], vistas = new Map<string, string[]>(), ouvintes = new Set<() => void>()
function certos(projeto: string): string[] {
  if (!vistas.has(projeto)) { const l = lerGuardado<string[]>(guarda(projeto), VAZIA); vistas.set(projeto, Array.isArray(l) ? l : VAZIA) }
  return vistas.get(projeto)!
}
export function estaCerto(projeto: string, x: Parada) {
  const l = [...new Set([...certos(projeto), x.chave])]
  vistas.set(projeto, l); gravarGuardado(guarda(projeto), l)
  ouvintes.forEach((f) => f())
}

/** O que foi cortado do vídeo não conta; numa emenda vale o que aparece de qualquer um dos lados. */
const aparece = (e: Edl, d: Desfoque, s: number) => [-0.05, 0.05].some((x) => paraFinal(e, d.video, Math.max(d.inicio, s + x)) !== null)
/** A marca nova é a volta deste alvo, e não a de outra parada mais adiante do mesmo borrão? */
const volta = (d: Desfoque, x: ParadaBorrao, s: number) => s > x.s - 0.05 && !paradasDe(d).some((y) => y.s > x.s + 0.05 && y.s <= s + 0.05)
/** Outro borrão do mesmo tipo assumiu: colado neste ponto ou, se o alvo tinha saído, de onde ele voltou. */
const assumido = (p: Projeto, d: Desfoque, x: ParadaBorrao) => p.desfoques.some((o) => o.id !== d.id && o.video === d.video && o.motivo === d.motivo
  && (x.motivo === 'saiu' ? volta(d, x, o.s ?? o.inicio) : o.inicio <= x.s + 0.5 && o.fim > x.s + 0.05))
const valem = (p: Projeto, e: Edl): Parada[] => p.desfoques.flatMap((d) => paradasDe(d).map((x): Parada => ({ ...x, d, t: finalMaisPerto(e, d.video, x.s), chave: `${d.id}:${x.s.toFixed(2)}` })))
  .filter((x) => aparece(e, x.d, x.s) && !assumido(p, x.d, x) && (x.motivo !== 'saiu' || p.trechos.some((t) => t.video === x.d.video && t.fim > x.s + 0.05)))
const conferida = (x: Parada, ok: string[]) => x.motivo === 'saiu' && ok.includes(x.chave)
/** As que esperam a pessoa: primeiro onde o alvo se perdeu, depois onde ele saiu da imagem, cada grupo na ordem do vídeo. */
export const paradasAVer = (p: Projeto, e: Edl, ok: string[]): Parada[] => valem(p, e).filter((x) => !conferida(x, ok)).sort((a, b) => Number(a.motivo === 'saiu') - Number(b.motivo === 'saiu') || a.t - b.t)
const useCertos = (p: Projeto) => useSyncExternalStore((f) => { ouvintes.add(f); return () => { ouvintes.delete(f) } }, () => certos(p.id))
export function useParadas(p: Projeto, e: Edl): Parada[] {
  const ok = useCertos(p)
  return useMemo(() => paradasAVer(p, e, ok), [p, e, ok])
}
/** As que a pessoa marcou com "Está certo": não avisam mais nada, mas Gerar continua mostrando. */
export function useConferidas(p: Projeto, e: Edl): Parada[] {
  const ok = useCertos(p)
  return useMemo(() => valem(p, e).filter((x) => conferida(x, ok)).sort((a, b) => a.t - b.t), [p, e, ok])
}
