// Dados sinteticos: 10 min de video, 600 palavras (ou n), 60 itens em 5 faixas. Nada de filmagem real.
export type FaixaId = 'video' | 'legenda' | 'texto' | 'efeito' | 'midia' | 'musica'
export interface Item { id: string; faixa: FaixaId; ini: number; fim: number; rotulo: string }
export interface Palavra { ini: number; fim: number; w: string }
const PAL = ['hoje', 'eu', 'fiz', 'trezentos', 'conto', 'no', 'corre', 'mano', 'bora', 'pra', 'mais', 'uma', 'corrida', 'agora']
function rng(s: number) { return () => { s = (s * 1664525 + 1013904223) % 4294967296; return s / 4294967296 } }
export function gerar(nPal = 600, nItens = 60, dur = 600) {
  const r = rng(7)
  const palavras: Palavra[] = []
  const passo = dur / nPal
  for (let i = 0; i < nPal; i++) {
    const ini = i * passo + r() * passo * 0.15
    palavras.push({ ini, fim: ini + Math.min(passo * 0.8, 0.45), w: PAL[i % PAL.length] })
  }
  const faixas: FaixaId[] = ['texto', 'efeito', 'midia', 'texto', 'efeito', 'musica']
  const itens: Item[] = []
  const fim: Record<string, number> = {}
  for (let i = 0; i < nItens; i++) {
    const faixa = faixas[i % faixas.length]
    let ini = (i / nItens) * (dur - 8) + r() * 2
    ini = Math.max(ini, (fim[faixa] ?? 0) + 0.2)
    const f = ini + 1.2 + r() * 2.5
    fim[faixa] = f
    itens.push({ id: `t${i}`, faixa, ini, fim: f, rotulo: ['R$ 300', 'Zoom', 'Risada', '22h', 'Tremor', 'Musica'][i % 6] })
  }
  // 9 trechos de video (cortes no meio)
  for (let i = 0; i < 9; i++) itens.push({ id: `v${i}`, faixa: 'video', ini: (i * dur) / 9 + 0.05, fim: ((i + 1) * dur) / 9 - 0.05, rotulo: `GH0105${i}` })
  return { palavras, itens, dur }
}
