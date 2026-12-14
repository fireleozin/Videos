// Nomes em português dos estilos que o motor conhece (GET /api/aparencia/opcoes). Estilo novo que o motor trouxer e
// que ainda não está aqui aparece com o próprio nome arrumado ("marca_texto" → "Marca texto"), sem quebrar a tela.

export const NOMES_LEGENDA: Record<string, { nome: string; texto: string }> = {
  padrao: { nome: 'Padrão', texto: 'Palavra falada agora na cor de destaque.' },
  caixa: { nome: 'Caixa', texto: 'Cada palavra numa caixa escura, fácil de ler em qualquer fundo.' },
  karaoke: { nome: 'Karaokê', texto: 'As palavras se enchem de cor conforme são faladas.' },
  pulo: { nome: 'Pulo', texto: 'A palavra falada agora cresce um pouco.' },
  enfase: { nome: 'Ênfase', texto: 'Tudo branco; só as palavras fortes (números, valores, “nunca”…) na cor de destaque.' },
  explosao: { nome: 'Explosão', texto: 'A palavra forte entra grande, com um tranco.' },
  uma_palavra: { nome: 'Uma palavra', texto: 'Uma palavra por vez, bem grande no meio da tela.' },
  minimalista: { nome: 'Minimalista', texto: 'Letra mais fina, sem contorno pesado. Discreta.' },
  revelar: { nome: 'Revelar', texto: 'A frase aparece apagada e cada palavra acende quando é falada.' },
  marca_texto: { nome: 'Marca-texto', texto: 'Uma faixa colorida passa por trás da palavra falada.' },
  empilhado: { nome: 'Empilhado', texto: 'Duas linhas curtas, uma em cima da outra, a de baixo maior.' },
  neon: { nome: 'Neon', texto: 'Letras com brilho colorido em volta.' },
  editorial: { nome: 'Editorial', texto: 'Letra de revista, caixa alta e baixa, sem exagero.' },
  conversa: { nome: 'Conversa', texto: 'Cada pessoa num balão, como numa conversa de celular.' },
  emoji: { nome: '+ Emoji', texto: 'A legenda ganha um emoji no fim das frases fortes.' },
}

export const NOMES_GANCHO: Record<string, { nome: string; texto: string }> = {
  atual: { nome: 'Caixa colorida', texto: 'O de sempre: texto escuro numa caixa colorida.' },
  palavra_destaque: { nome: 'Palavra em destaque', texto: 'Letras grandes brancas com contorno; a palavra forte em amarelo.' },
  fita: { nome: 'Fita', texto: 'Duas faixas inclinadas, preta e amarela, como fita de aviso.' },
  pergunta: { nome: 'Pergunta', texto: 'Caixa branca arredondada, escrito como a pessoa fala.' },
  contorno_gigante: { nome: 'Contorno gigante', texto: 'Texto enorme com contorno grosso; a 1ª linha maior.' },
  noticia: { nome: 'Notícia', texto: 'Rótulo vermelho (“URGENTE”) e tarja escura, como no jornal.' },
}

const arrumar = (id: string) => {
  const t = id.replace(/[_-]+/g, ' ').trim()
  return t ? t[0].toUpperCase() + t.slice(1) : id
}

export const nomeLegenda = (id: string) => NOMES_LEGENDA[id] ?? { nome: arrumar(id), texto: '' }
export const nomeGancho = (id: string) => NOMES_GANCHO[id] ?? { nome: arrumar(id), texto: '' }

/** Listas usadas quando o app (motor) ainda não respondeu a /api/aparencia/opcoes. */
export const LEGENDAS_PADRAO = ['padrao', 'caixa', 'karaoke', 'pulo', 'enfase']
export const GANCHOS_PADRAO = ['atual', 'palavra_destaque', 'fita', 'pergunta', 'contorno_gigante', 'noticia']
