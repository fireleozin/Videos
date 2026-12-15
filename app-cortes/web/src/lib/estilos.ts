// Nomes em português dos estilos que o motor conhece (GET /api/aparencia/opcoes). Estilo novo que o motor trouxer e
// que ainda não está aqui aparece com o próprio nome arrumado ("marca_texto" → "Marca texto"), sem quebrar a tela.

export const NOMES_LEGENDA: Record<string, { nome: string; texto: string }> = {
  padrao: { nome: 'Clássico', texto: 'A palavra falada agora fica colorida.' },
  caixa: { nome: 'Caixa', texto: 'Cada palavra numa caixinha escura.' },
  karaoke: { nome: 'Karaokê', texto: 'As palavras vão se enchendo de cor.' },
  pulo: { nome: 'Pulo', texto: 'A palavra falada agora cresce e dá um pulinho.' },
  enfase: { nome: 'Ênfase', texto: 'Tudo branco; só a palavra forte colorida (dinheiro em verde).' },
  explosao: { nome: 'Explosão', texto: 'Letra de gibi, grande e torta, com sombra.' },
  uma_palavra: { nome: 'Uma palavra', texto: 'Uma palavra por vez, grande.' },
  minimalista: { nome: 'Minimalista', texto: 'Letra pequena e limpa, sem contorno.' },
  revelar: { nome: 'Revelar', texto: 'A frase aparece apagada e acende palavra por palavra.' },
  marca_texto: { nome: 'Marca-texto', texto: 'Faixa amarela atrás da palavra falada.' },
  empilhado: { nome: 'Empilhado', texto: 'Palavra forte gigante, empilhada à esquerda.' },
  neon: { nome: 'Neon', texto: 'Letras brancas que brilham: a palavra falada em rosa, as outras em azul.' },
  editorial: { nome: 'Editorial', texto: 'Letra de revista; a palavra forte em itálico.' },
  conversa: { nome: 'Conversa', texto: 'Balão de mensagem, como no celular.' },
  branca: { nome: 'Só letra branca', texto: 'Letra branca grande, em caixa alta, sem tarja; cada palavra aparece só quando é dita. Padrão da narração.' },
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

/** Controles da aba Legenda. Conferido em cortes_app/legendas.py (1.4.0): a fonte vem sempre do estilo (nenhum
 *  estilo lê a "fonte" da Aparência); os estilos novos ignoram o "contorno"; "palavras por vez" só vale nos de antes
 *  e em explosão (até 2), marca-texto e neon (até 3); "uma palavra" é sempre 1. */
export type ControleLegenda = 'cor' | 'cor_destaque' | 'contorno' | 'tamanho' | 'posicao' | 'palavras' | 'emoji'
const TODOS: ControleLegenda[] = ['cor', 'cor_destaque', 'contorno', 'tamanho', 'posicao', 'palavras', 'emoji']
export const CONTROLES_LEGENDA: Record<string, ControleLegenda[]> = {
  padrao: TODOS, caixa: TODOS, karaoke: TODOS, pulo: TODOS, enfase: TODOS,
  explosao: ['cor', 'cor_destaque', 'tamanho', 'posicao', 'palavras', 'emoji'],
  uma_palavra: ['cor', 'cor_destaque', 'tamanho', 'posicao', 'emoji'],
  minimalista: ['cor', 'tamanho', 'posicao', 'emoji'],
  revelar: ['cor', 'cor_destaque', 'tamanho', 'posicao', 'emoji'],
  marca_texto: ['cor', 'cor_destaque', 'tamanho', 'posicao', 'palavras', 'emoji'],
  empilhado: ['cor', 'cor_destaque', 'tamanho', 'posicao', 'emoji'],
  neon: ['tamanho', 'posicao', 'palavras', 'emoji'],
  editorial: ['cor', 'tamanho', 'posicao', 'emoji'],
  conversa: ['tamanho', 'posicao'],
  branca: ['tamanho', 'posicao'],
}
/** Máximo de palavras por vez que o estilo aceita (o controle da Aparência só diminui). */
export const MAX_PALAVRAS_ESTILO: Record<string, number> = { explosao: 2, marca_texto: 3, neon: 3 }
export const vale = (estilo: string, c: ControleLegenda) => (CONTROLES_LEGENDA[estilo] ?? TODOS).includes(c)
