// 1.6.1: link para o Publicar de um vídeo pronto. "Os dois" tem duas versões com o mesmo item_id: a curta leva v=curta
// (sem ele, o Publicar abriria a longa).
export interface AlvoPublicar { lote: string; item_id: string; versao?: 'longa' | 'curta' }

export function linkPublicar(c: AlvoPublicar): string {
  return `/publicar?lote=${encodeURIComponent(c.lote)}&item=${encodeURIComponent(c.item_id)}${c.versao === 'curta' ? '&v=curta' : ''}`
}

/** Chave única de um vídeo pronto (lote/item, mais /curta na versão curta). */
export const chaveVideo = (c: AlvoPublicar) => `${c.lote}/${c.item_id}${c.versao === 'curta' ? '/curta' : ''}`

/** "curta (Reels/TikTok)" / "longa (YouTube)" para as listas; null quando o vídeo é único. */
export function rotuloVersao(v?: 'longa' | 'curta'): string | null {
  return v === 'curta' ? 'curta (Reels/TikTok)' : v === 'longa' ? 'longa (YouTube)' : null
}
