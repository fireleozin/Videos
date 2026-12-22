// Exemplos do chat vazio, tirados da fala do próprio vídeo: a pessoa vê que o app já ouviu o que ela disse.
import type { Fala } from '../../../api/tiposDestaq'

const COMUNS = new Set(('agora ainda algum alguma antes aquela aquele aqui assim bastante cada coisa como comigo contigo dela dele depois dessa desse desta deste dizer dois duas durante '
  + 'entao então entre essa esse esta estar estava estou estão está fazer ficar ficou foram gente grande hoje isso minha minhas mais mas mesmo muito muita nada nessa nesse nossa nosso nunca onde outra outro '
  + 'para pela pelo pessoa poder porque porquê pouco primeira primeiro pode quando quanto quase quem quer sempre sobre também talvez tempo tenho tinha todo toda todos todas tudo uma umas vamos '
  + 'você voces vocês aquilo aí né tipo cara mano falar falei fala voltar segundo acho então').split(' '))
// não vira exemplo escrito na tela
const FEIA = /^(porra|merda|caral|carai|foda|fod|put[ao]|cacete|bost|cuz|buc|viad|desgra)/i
const VALOR: Record<string, number> = {
  vinte: 20, trinta: 30, quarenta: 40, cinquenta: 50, sessenta: 60, setenta: 70, oitenta: 80, noventa: 90, cem: 100, cento: 100, duzentos: 200, trezentos: 300,
  quatrocentos: 400, quinhentos: 500, seiscentos: 600, setecentos: 700, oitocentos: 800, novecentos: 900,
}
const MOEDA = /^(reais|real|conto|contos|pila|mangos)$/
const limpa = (w: string) => w.toLowerCase().replace(/[^\p{L}\p{N}]/gu, '')

/** "trezentos conto" → 300; null = não é um valor simples */
function valorDito(ws: string[], k: number): { dito: string; valor: number } | null {
  if (!MOEDA.test(ws[k])) return null
  const a = ws[k - 1] ?? ''
  if (/^\d{1,5}$/.test(a)) return { dito: `${a} ${ws[k]}`, valor: Number(a) }
  if (!VALOR[a] || a === 'cento') return null
  if (ws[k - 2] === 'e') return VALOR[ws[k - 3]] >= 100 && VALOR[a] < 100 ? { dito: ws.slice(k - 3, k + 1).join(' '), valor: VALOR[ws[k - 3]] + VALOR[a] } : null
  return { dito: `${a} ${ws[k]}`, valor: VALOR[a] }
}

export function exemplosDaFala(fala: Fala | null): string[] {
  // os mais curtos primeiro: numa olhada a pessoa entende que é só falar
  const curtos = ['bota uma risada aqui', 'dá um zoom aqui'], semFala = [...curtos, 'escreve OLHA ISSO aqui']
  const palavras = Object.values(fala ?? {}).flatMap((v) => v.frases.flatMap((f) => f.palavras)).slice(0, 6000)
  if (palavras.length < 12) return semFala
  const ws = palavras.map((p) => limpa(p[2]))
  const vezes = new Map<string, number>()
  for (const w of ws) vezes.set(w, (vezes.get(w) ?? 0) + 1)
  const out: string[] = []
  for (let k = 1; k < ws.length && !out.length; k++) {
    const v = valorDito(ws, k)
    if (v) out.push(`quando eu falar ${v.dito}, coloca R$ ${v.valor.toLocaleString('pt-BR')}`)
  }
  // palavra que só aparece uma vez: o app acha o ponto sem perguntar qual delas
  const forte = ws.map((w, k) => ({ w, k })).filter(({ w, k }) => w.length >= 5 && vezes.get(w) === 1 && !COMUNS.has(w) && !VALOR[w] && !FEIA.test(w) && !/\d/.test(w) && palavras[k][3] >= 0.6)
    .sort((a, b) => Math.min(b.w.length, 9) - Math.min(a.w.length, 9) || a.k - b.k).slice(0, 2)
  if (forte[0]) out.push(`quando eu falar ${forte[0].w}, dá um zoom`)
  if (forte[1] && out.length < 2) out.push(`quando eu falar ${forte[1].w}, escreve ${forte[1].w.toUpperCase()}`)
  return [...curtos, ...out, ...semFala.slice(2)].slice(0, 3)
}
