// O que uma pergunta do app espera de volta, para o cartão trazer os meios de responder mesmo que o app não mande botão.
import type { RespostaChat } from '../../../api/tiposDestaq'

/** momento = um ponto do vídeo; faixa = de um ponto a outro; cor; texto = só escrevendo ou falando */
export type Espera = 'momento' | 'faixa' | 'cor' | 'texto'

export function oQueEspera(r: Pick<RespostaChat, 'tipo' | 'pergunta' | 'resumo'>): Espera {
  // a fala não existe: o que falta é onde pôr
  if (r.tipo === 'nao_achei') return 'momento'
  const t = (r.pergunta || r.resumo || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
  if (/\b(qual|que|em que|de que)( e)?( a)? cor\b/.test(t)) return 'cor'
  if (/de onde (ate|a) onde|de onde.*diga os tempos|quais (os )?tempos/.test(t)) return 'faixa'
  // "Quando você falar o quê?" pede palavras, não um ponto
  if (/falar o que|disser o que|quando (eu|voce) falar/.test(t)) return 'texto'
  if (/\bonde\b|\bem que (momento|ponto|parte|minuto|hora)\b|\bqual( e)?( o)? (momento|ponto|minuto)\b|\bquando( (e|entra|comeca|coloco|ponho|eu coloco|eu ponho))?\s*\?|\bdiga (o|me o) (tempo|minuto|momento)\b/.test(t)) return 'momento'
  return 'texto'
}

const AVISO = 'destaq:responder-pergunta', VOLTA = 'destaq:frase-de-volta'
export interface FraseDeVolta { frase: string; agulha: { video: string; s: number } | null; /** o botão continua lá: com o campo ocupado, a tela diz por que a frase não voltou */ deNovo?: boolean }
/** O que a pessoa escrever a seguir responde ESTA pergunta (podem estar várias abertas). */
export const responderEscrevendo = (pendencia: string) => window.dispatchEvent(new CustomEvent(AVISO, { detail: pendencia }))
/** "Não era isso": a frase volta ao campo, com o ponto do vídeo em que foi dita, para a pessoa corrigir. */
export const devolverFrase = (x: FraseDeVolta) => window.dispatchEvent(new CustomEvent(VOLTA, { detail: x }))
const ouvir = <T,>(nome: string, f: (x: T) => void) => {
  const g = (e: Event) => f((e as CustomEvent<T>).detail)
  window.addEventListener(nome, g)
  return () => window.removeEventListener(nome, g)
}
export const aoResponderEscrevendo = (f: (pendencia: string) => void) => ouvir(AVISO, f)
export const aoDevolverFrase = (f: (x: FraseDeVolta) => void) => ouvir(VOLTA, f)
