// Onde cada coisa fica no quadro, em % (centro e largura).
import type { Item } from '../../../api/tiposDestaq.ts'
export interface Lugar { x: number; y: number; larg: number }
/** O meme em "auto": de lado, abaixo do texto do alto e acima da legenda. O app decide o lugar final ao gerar. */
export function lugarDaMidia(i: Item, vertical: boolean): Lugar {
  const larg = i.pos?.larg_pct ?? (i.origem === 'emoji' ? (vertical ? 26 : 14) : vertical ? 40 : 26)
  if (i.pos?.modo === 'livre') return { x: i.pos.x_pct ?? 50, y: i.pos.y_pct ?? 50, larg }
  const y = i.pos?.modo === 'alta' ? 22 : i.pos?.modo === 'media' ? 46 : i.pos?.modo === 'baixa' ? 60 : vertical ? 42 : 34
  return { x: i.pos?.modo && i.pos.modo !== 'auto' ? 50 : vertical ? 64 : 80, y, larg }
}
/** Altura do texto sem .ass para olhar (só enquanto a legenda não chegou). */
export function lugarDoTexto(i: Item, vertical: boolean): { x: number; y: number } {
  if (i.pos?.modo === 'livre') return { x: i.pos.x_pct ?? 50, y: i.pos.y_pct ?? 50 }
  return { x: 50, y: i.pos?.modo === 'baixa' ? 62 : i.pos?.modo === 'media' ? 44 : vertical ? 20.5 : 14 }
}
