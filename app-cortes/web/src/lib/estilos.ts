// Nomes em português dos estilos que o motor conhece (GET /api/aparencia/opcoes). Estilo novo que o motor trouxer e
// que ainda não está aqui aparece com o próprio nome arrumado ("marca_texto" → "Marca texto"), sem quebrar a tela.

export const NOMES_LEGENDA: Record<string, { nome: string; texto: string }> = {
  padrao: { nome: 'Clássico', texto: 'A palavra falada agora fica colorida.' },
  caixa: { nome: 'Caixa', texto: 'Cada palavra numa caixinha escura.' },
  karaoke: { nome: 'Karaokê', texto: 'As palavras vão se enchendo de cor.' },
  pulo: { nome: 'Pulo', texto: 'A palavra falada agora dá um pulinho.' },
  enfase: { nome: 'Ênfase', texto: 'Tudo branco; só as palavras fortes coloridas.' },
  explosao: { nome: 'Explosão', texto: 'Letra de gibi, grande e torta, com sombra.' },
  uma_palavra: { nome: 'Uma palavra', texto: 'Uma palavra por vez, grande.' },
  minimalista: { nome: 'Minimalista', texto: 'Letra pequena e limpa, sem contorno.' },
  revelar: { nome: 'Revelar', texto: 'A frase aparece apagada e acende palavra por palavra.' },
  marca_texto: { nome: 'Marca-texto', texto: 'Faixa amarela atrás da palavra falada.' },
  empilhado: { nome: 'Empilhado', texto: 'Palavra forte gigante, empilhada à esquerda.' },
  neon: { nome: 'Neon', texto: 'Letras brancas com brilho rosa e azul.' },
  editorial: { nome: 'Editorial', texto: 'Letra de revista; a palavra forte em itálico.' },
  conversa: { nome: 'Conversa', texto: 'Balão de mensagem, como no celular.' },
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
