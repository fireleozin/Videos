// Temas da interface: as cores vivem em variáveis CSS (index.css). Aqui ficam a troca de tema e o atalho para SVG.

export type Tema = 'faixa' | 'painel' | 'grafite' | 'brasa'
export const TEMAS: { id: Tema; nome: string; texto: string; amostra: [string, string, string] }[] = [
  { id: 'faixa', nome: 'Faixa', texto: 'Amarelo de faixa sobre asfalto', amostra: ['#131412', '#2C2D2A', '#FFC72C'] },
  { id: 'painel', nome: 'Painel noturno', texto: 'Verde-água do painel do carro', amostra: ['#0C1315', '#212D32', '#2DD4BF'] },
  { id: 'grafite', nome: 'Grafite', texto: 'Cinza neutro de ilha de edição', amostra: ['#151515', '#2E2E2E', '#F2F2F2'] },
  { id: 'brasa', nome: 'Brasa', texto: 'Coral nos botões, grafite quente', amostra: ['#0F0F11', '#2B2B31', '#FF5A36'] },
]

const CHAVE = 'tema_interface'
export const ehTema = (t: unknown): t is Tema => t === 'faixa' || t === 'painel' || t === 'grafite' || t === 'brasa'

export function temaSalvo(): Tema {
  try {
    const t = localStorage.getItem(CHAVE)
    return ehTema(t) ? t : 'faixa'
  } catch {
    return 'faixa'
  }
}

export function aplicarTema(t: Tema) {
  document.documentElement.dataset.tema = t
  try { localStorage.setItem(CHAVE, t) } catch { /* sem armazenamento */ }
}

/** Cor do tema para atributos de SVG/estilo: cor('tl-corte'), cor('primario', .3) */
export const cor = (variavel: string, alfa = 1) => `rgb(var(--${variavel}) / ${alfa})`
