// Onde cada coisa fica no quadro, em % (centro e largura).
import type { Item } from '../../../api/tiposDestaq.ts'
export interface Lugar { x: number; y: number; larg: number }
/** O app achou um lugar livre para o meme em "auto" e mandou os números. Enquanto não chegam: de lado, abaixo do texto do alto
 *  e acima da legenda. */
export function lugarDaMidia(i: Item, vertical: boolean): Lugar {
  if (i.tela_cheia) return { x: 50, y: 50, larg: 100 }
  const larg = i.pos?.larg_pct ?? (i.origem === 'emoji' ? (vertical ? 26 : 14) : vertical ? 40 : 26), modo = i.pos?.modo ?? 'auto'
  if (modo === 'livre' || (modo === 'auto' && i.pos?.x_pct !== undefined && i.pos.y_pct !== undefined)) return { x: i.pos?.x_pct ?? 50, y: i.pos?.y_pct ?? 50, larg }
  const y = modo === 'alta' ? 22 : modo === 'media' ? 46 : modo === 'baixa' ? 60 : vertical ? 42 : 34
  return { x: modo !== 'auto' ? 50 : vertical ? 64 : 80, y, larg }
}
/** Como a imagem se mistura com o vídeo, no jeito do navegador. null = só o vídeo pronto sabe tirar o fundo (verde): mostrar o
 *  arquivo como ele é cobriria a cena. */
export function misturaDe(i: Item): 'normal' | 'screen' | 'multiply' | null {
  const m = i.modo ?? ''
  if (['screen', 'screen_rapido', 'lumakey', 'colorkey_preto'].includes(m)) return 'screen'
  return m === 'multiply' ? 'multiply' : m.startsWith('colorkey') ? null : 'normal'
}
/** Altura do texto sem .ass para olhar (só enquanto a legenda não chegou). */
export function lugarDoTexto(i: Item, vertical: boolean): { x: number; y: number } {
  if (i.pos?.modo === 'livre') return { x: i.pos.x_pct ?? 50, y: i.pos.y_pct ?? 50 }
  return { x: 50, y: i.pos?.modo === 'baixa' ? 62 : i.pos?.modo === 'media' ? 44 : vertical ? 20.5 : 14 }
}
