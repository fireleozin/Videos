// Texto novo no mesmo momento de outro: entra logo abaixo dele, para os dois se lerem.
import type { Item, Op } from '../../../api/tiposDestaq'
import { janelaFinal } from '../../../lib/destaq/edl.ts'
import type { Editor } from '../editor'
import { lugarDoTexto } from '../previa/lugar'

/** não havia lugar livre: o texto ficou em cima de outro (quem avisa é o Colocar) */
export const TEXTO_EM_CIMA = 'destaq:texto-em-cima'
/** tamanho da letra de cada estilo, num quadro de 1080 de lado menor (os mesmos números do vídeo pronto) */
const LETRA: Record<string, number> = { contorno: 124, dinheiro: 150, tarja: 76 }
/** daqui para baixo é a legenda */
const LIMITE = 62, FOLGA = 0.5
/** metade da altura do texto, em % do quadro. É uma conta aproximada: quem quebra as linhas de verdade é o vídeo pronto. */
function meiaAltura(i: Pick<Item, 'texto' | 'estilo' | 'tamanho'>, vertical: boolean, linhas?: number): number {
  const [w, h] = vertical ? [1080, 1920] : [1920, 1080], letra = ((LETRA[i.estilo ?? 'contorno'] ?? 124) * (i.tamanho ?? 100)) / 100
  const n = linhas ?? Math.min(3, (i.texto ?? '').split('\n').reduce((s, x) => s + Math.max(1, Math.ceil((x.length * letra * 0.6) / (w * 0.84))), 0))
  return ((n * letra * 1.2) / h) * 50
}
/** `cheio`: há textos em todos os lugares daquele momento, e o novo fica no de sempre. */
export function semCobrir(ed: Pick<Editor, 'edl' | 'projeto'>, op: Op): { op: Op; cheio?: boolean } {
  if (op.op !== 'texto.inserir' || op.pos) return { op }
  const novo = op as unknown as Item, j = janelaFinal(ed.edl, novo), vertical = ed.projeto.formato === 'vertical'
  if (!j) return { op }
  const outros = ed.projeto.itens.filter((i) => i.tipo === 'texto' && i.ligado).flatMap((i) => {
    const k = janelaFinal(ed.edl, i)
    return k && k[0] < j[1] - 0.05 && k[1] > j[0] + 0.05 ? [{ y: lugarDoTexto(i, vertical).y, meia: meiaAltura(i, vertical) }] : []
  })
  const cobre = (y: number, meia: number) => outros.filter((o) => Math.abs(o.y - y) < o.meia + meia - 0.01)
  let y = lugarDoTexto(novo, vertical).y, batem = cobre(y, meiaAltura(novo, vertical))
  if (!batem.length) return { op }
  // a pessoa ainda vai escrever: guarda lugar para duas linhas
  const meia = meiaAltura(novo, vertical, 2)
  while (batem.length) { y = Math.max(...batem.map((o) => o.y + o.meia)) + meia + FOLGA; batem = cobre(y, meia) }
  return y > LIMITE ? { op, cheio: true } : { op: { ...op, pos: { modo: 'livre', x_pct: 50, y_pct: Math.round(y * 10) / 10 } } }
}
