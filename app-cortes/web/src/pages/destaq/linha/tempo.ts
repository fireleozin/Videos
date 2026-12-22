// As contas da linha do tempo, sem React e sem DOM. Tudo aqui está no tempo FINAL (segundos), menos o que diz "origem".
import type { Fala, Item, JeitoPausa, Palavra, Projeto, TrocaLegenda } from '../../../api/tiposDestaq'
import { cortados, finalMaisPerto, finalParaMontado, janelaDaNarracao, janelaFinal, montadoParaFinal, montarEdl, paraFinal, paraOrigem, pedacosFinais } from '../../../lib/destaq/edl.ts'
import type { Edl, Lugar, PausaEdl, PedacoFinal } from '../../../lib/destaq/edl.ts'

export const PXS_MIN = 0.2
export const PXS_MAX = 240
/** abaixo disto a linha vira risquinhos: vídeo comprido abre rolando de lado em vez de espremido */
const PXS_INICIAL = 8
export const GRUDA_PX = 8
/** espaço depois do fim do vídeo, onde fica o "+" de pôr mais vídeos */
export const SOBRA = 56
export const MENOR_ITEM = 0.1
const MENOR_PEDACO = 0.3
/** corte maior que isto separa: um item não fica com um pé de cada lado */
const VAO = 1

export const prender = (x: number, a: number, b: number) => Math.min(Math.max(x, a), Math.max(a, b))
const r3 = (v: number) => Math.round(v * 1000) / 1000
export const pxsDeTudo = (larg: number, dur: number) => prender((larg - SOBRA) / Math.max(dur, 1), PXS_MIN, PXS_MAX)
export const pxsInicial = (larg: number, dur: number) => { const t = pxsDeTudo(larg, dur); return Math.min(t >= PXS_INICIAL * 0.6 ? t : PXS_INICIAL, 60) }

/** índice do primeiro valor >= x */
export function busca(v: ArrayLike<number>, x: number): number {
  let a = 0, b = v.length
  while (a < b) { const m = (a + b) >> 1; if (v[m] < x) a = m + 1; else b = m }
  return a
}
export function grudar(v: Float64Array, x: number, tol: number): { x: number; grudou: boolean } {
  const i = busca(v, x)
  let m = x, d = tol, grudou = false
  for (const k of [i - 1, i]) if (k >= 0 && k < v.length) { const e = Math.abs(v[k] - x); if (e <= d) { d = e; m = v[k]; grudou = true } }
  return { x: m, grudou }
}

// ------------------------------------------------------------------ vídeo
/** Um pedaço de vídeo inteiro na linha (as pausas e palavras tiradas de dentro dele não o dividem). */
export interface Bloco { trecho: string; video: string; a: number; b: number }
export function blocos(ps: PedacoFinal[]): Bloco[] {
  const out: Bloco[] = []
  for (const p of ps) {
    const u = out[out.length - 1]
    if (u && u.trecho === p.trecho) u.b = p.em + p.dur
    else out.push({ trecho: p.trecho, video: p.video, a: p.em, b: p.em + p.dur })
  }
  return out
}
/** Sequência em que o vídeo de origem anda para a frente sem pulo grande: onde cabe um item inteiro. */
export interface Seguido { a: number; b: number; video: string }
export function seguidos(ps: PedacoFinal[]): Seguido[] {
  const out: Seguido[] = []
  let fim = 0
  for (const p of ps) {
    const u = out[out.length - 1]
    if (u && u.video === p.video && p.ini >= fim - 0.002 && p.ini - fim <= VAO) u.b = p.em + p.dur
    else out.push({ a: p.em, b: p.em + p.dur, video: p.video })
    fim = p.fim
  }
  return out
}
const noSeguido = (cs: Seguido[], t: number) => { let k = 0; while (k + 1 < cs.length && cs[k + 1].a <= t + 1e-4) k++; return k }

// ------------------------------------------------------------------ fala
export interface PalavrasNaLinha { ini: Float64Array; fim: Float64Array; txt: string[]; some: boolean[] }
/** De longe, a frase inteira numa barra só: palavra por palavra viraria um chiado. */
export function frasesNaLinha(w: PalavrasNaLinha): PalavrasNaLinha {
  const ini: number[] = [], fim: number[] = [], txt: string[] = [], some: boolean[] = []
  for (let i = 0; i < w.ini.length; i++) {
    const k = ini.length - 1
    if (k >= 0 && w.ini[i] - fim[k] < 0.22 && w.ini[i] >= fim[k] - 0.01 && some[k] === w.some[i]) { fim[k] = w.fim[i]; txt[k] += ` ${w.txt[i]}` } else { ini.push(w.ini[i]); fim.push(w.fim[i]); txt.push(w.txt[i]); some.push(w.some[i]) }
  }
  return { ini: Float64Array.from(ini), fim: Float64Array.from(fim), txt, some }
}
export interface PausaNaLinha extends PausaEdl { a: number; b: number }
/** onde uma palavra riscada ou pausa cortada saiu */
export interface Emenda { t: number; risco?: string; pausa?: PausaEdl }

const limpa = (t: string) => t.toLowerCase().replace(/[^\p{L}\p{N}]/gu, '')
function comTrocas(ps: Palavra[], video: string, trocas: TrocaLegenda[]): string[] {
  const todas = new Map(trocas.filter((t) => t.todas && !/\s/.test(t.de.trim())).map((t) => [limpa(t.de), t.para]))
  const aqui = trocas.filter((t) => !t.todas && t.video === video)
  return ps.map((p, k) => {
    const x = aqui.find((t) => p[0] >= t.inicio! - 0.02 && p[0] < t.fim!)
    if (x) return k > 0 && ps[k - 1][0] >= x.inicio! - 0.02 ? '' : x.para
    return todas.get(limpa(p[2])) ?? p[2]
  })
}
export function palavrasNaLinha(ps: PedacoFinal[], fala: Fala | null, legenda: Projeto['legenda']): PalavrasNaLinha {
  const ini: number[] = [], fim: number[] = [], txt: string[] = [], some: boolean[] = []
  const por: Record<string, { ps: Palavra[]; ini: number[]; txt: string[] }> = {}
  for (const [v, f] of Object.entries(fala ?? {})) {
    const x = f.frases.flatMap((q) => q.palavras)
    por[v] = { ps: x, ini: x.map((p) => p[0]), txt: comTrocas(x, v, legenda.trocas) }
  }
  let antes = ''
  for (const p of ps) {
    const v = por[p.video]
    if (!v || p.parado) { antes = ''; continue }
    for (let i = Math.max(0, busca(v.ini, p.ini) - 1); i < v.ps.length && v.ini[i] < p.fim; i++) {
      const a = Math.max(v.ps[i][0], p.ini), b = Math.min(v.ps[i][1], p.fim)
      if (b - a < 0.03) continue
      const x = p.em + (a - p.ini) / p.vel, y = p.em + (b - p.ini) / p.vel, quem = `${p.video}:${i}`
      if (quem === antes && x - fim[fim.length - 1] < 0.02) { fim[fim.length - 1] = y; continue }
      ini.push(x); fim.push(y); txt.push(v.txt[i])
      some.push(legenda.esconder.some((e) => e.video === p.video && a >= e.inicio - 0.01 && a < e.fim))
      antes = quem
    }
  }
  return { ini: Float64Array.from(ini), fim: Float64Array.from(fim), txt, some }
}
export function pausasNaLinha(edl: Edl, ps: PedacoFinal[]): PausaNaLinha[] {
  const out: PausaNaLinha[] = []
  for (const x of edl.pausas) {
    if (x.jeito === 'cortar') continue
    let u: PausaNaLinha | null = null
    for (const p of ps) {
      if (p.video !== x.video || p.parado) continue
      const a = Math.max(x.inicio, p.ini), b = Math.min(x.fim, p.fim)
      if (b - a < 0.03) continue
      const y0 = p.em + (a - p.ini) / p.vel, y1 = p.em + (b - p.ini) / p.vel
      if (u && y0 - u.b < 0.05) u.b = y1
      else { u = { ...x, a: y0, b: y1 }; out.push(u) }
    }
  }
  return out.sort((a, b) => a.a - b.a)
}
/** Só o que saiu de dentro de um pedaço que está no vídeo. */
export function emendas(p: Projeto, edl: Edl): Emenda[] {
  const dentro = (v: string, s: number) => p.trechos.some((t) => t.video === v && s > t.inicio && s < t.fim)
  const out: Emenda[] = []
  for (const r of p.riscos) if (r.ligado && dentro(r.video, (r.inicio + r.fim) / 2)) out.push({ t: finalMaisPerto(edl, r.video, r.inicio), risco: r.id })
  for (const x of edl.pausas) if (x.jeito === 'cortar' && dentro(x.video, (x.inicio + x.fim) / 2)) out.push({ t: finalMaisPerto(edl, x.video, x.inicio), pausa: x })
  return out
}
export const idPausa = (x: { video: string; inicio: number }) => `pausa-${x.video}-${x.inicio.toFixed(2)}`
export const mesmaPausa = (s: { video: string; inicio: number; fim: number }, x: { video: string; inicio: number; fim: number }) =>
  s.video === x.video && Math.min(s.fim, x.fim) - Math.max(s.inicio, x.inicio) > (x.fim - x.inicio) / 2
export const NOME_JEITO: Record<JeitoPausa, string> = { manter: 'como foi gravada', acelerar: 'acelerada', cortar: 'cortada' }

// ------------------------------------------------------------------ itens
export interface NaLinha { chave: string; a: number; b: number; fila: number; /** onde começa a próxima da mesma fila */ prox: number }
/** Janela na linha. O congelar que põe tempo a mais ocupa o tempo parado, não a cena que vem depois. */
export function janela(edl: Edl, ps: PedacoFinal[], i: Lugar & { acrescenta?: boolean }): [number, number] | null {
  if (i.tipo === 'congelar' && i.acrescenta) {
    const p = ps.find((x) => x.parado && x.video === i.video && Math.abs(x.ini - (i.inicio ?? 0)) < 0.04 && (!i.trecho || i.trecho === x.trecho))
    if (p) return [p.em, p.em + p.dur]
  }
  return janelaFinal(edl, i)
}
export const MAX_FILAS = 3
/** Várias coisas no mesmo tempo: uma embaixo da outra, até 3; o resto vira "+2". */
export function empilhar(lista: { chave: string; a: number; b: number }[]): { itens: NaLinha[]; filas: number; sobras: { a: number; b: number; chaves: string[] }[] } {
  const fins: number[] = [], ultima: NaLinha[] = [], itens: NaLinha[] = [], sobras: { a: number; b: number; chaves: string[] }[] = []
  for (const x of [...lista].sort((p, q) => p.a - q.a || p.b - q.b)) {
    let f = fins.findIndex((t) => t <= x.a + 0.02)
    if (f < 0 && fins.length < MAX_FILAS) { fins.push(0); f = fins.length - 1 }
    if (f >= 0) {
      const n: NaLinha = { ...x, fila: f, prox: Infinity }
      if (ultima[f]) ultima[f].prox = x.a
      ultima[f] = n; fins[f] = x.b; itens.push(n)
      continue
    }
    itens.push({ ...x, fila: -1, prox: x.b })
    const u = sobras[sobras.length - 1]
    if (u && x.a < u.b) { u.chaves.push(x.chave); u.b = Math.max(u.b, x.b) } else sobras.push({ a: x.a, b: x.b, chaves: [x.chave] })
  }
  return { itens, filas: Math.max(1, fins.length), sobras }
}

// ------------------------------------------------------------------ arrastar: do final para a origem
export interface Alvo { a: number; b: number; video: string; inicio: number; fim: number; trecho?: string; /** só na música: ela passa de um vídeo para o outro */ video_fim?: string }
export interface BaseArrasto {
  edl: Edl; seguidos: Seguido[]; a: number; b: number
  /** quanto o tempo desta base anda para cada segundo mostrado (câmera lenta: o próprio item estica a linha) */
  k: number
  durOrigem: number
  /** o fim é uma duração, não um ponto do vídeo (congelar que põe tempo a mais) */
  parado: boolean
  musica?: boolean
}
/** A música não se prende a uma cena: vai de um ponto a outro do vídeo pronto, mesmo que sejam de vídeos diferentes. */
export function musicaDe(edl: Edl, a: number, b: number): { video: string; inicio: number; video_fim: string; fim: number } | null {
  const o = paraOrigem(edl, a + 1e-4), f = paraOrigem(edl, Math.max(a, b - 5e-4))
  return o && f && { video: o.video, inicio: r3(o.s), video_fim: f.video, fim: r3(f.s + 5e-4) }
}
export const baseMusica = (edl: Edl, a: number, b: number): BaseArrasto =>
  ({ edl, seguidos: [{ a: 0, b: edl.total_final, video: '' }], a, b, k: 1, durOrigem: b - a, parado: false, musica: true })
export function baseArrasto(p: Projeto, fala: Fala | null, edl: Edl, ps: PedacoFinal[], x: Pick<Item, 'id' | 'video' | 'inicio' | 'fim'> & { tipo?: string; acrescenta?: boolean; trecho?: string | null }, a: number, b: number): BaseArrasto {
  const parado = x.tipo === 'congelar' && !!x.acrescenta
  const durOrigem = x.fim - x.inicio
  if (x.tipo === 'velocidade' || x.tipo === 'replay' || parado) {
    // sem ele: senão o lugar para onde vai dependeria de onde está
    const sem = montarEdl({ ...p, itens: p.itens.filter((i) => i.id !== x.id) }, { fala })
    const j = parado ? null : janelaFinal(sem, x)
    const a0 = j?.[0] ?? paraFinal(sem, x.video, x.inicio, x.trecho) ?? a, b0 = j?.[1] ?? a0 + (b - a)
    return { edl: sem, seguidos: seguidos(pedacosFinais(sem)), a: a0, b: b0, k: (b0 - a0) / Math.max(b - a, 0.01), durOrigem, parado }
  }
  return { edl, seguidos: seguidos(ps), a, b, k: 1, durOrigem, parado }
}
function naOrigem(z: BaseArrasto, a: number, b: number, cabe: boolean): Alvo | null {
  if (z.musica) { const m = musicaDe(z.edl, a, b); return m && { a, b, ...m } }
  const o = paraOrigem(z.edl, a + 1e-4)
  if (!o) return null
  const f = z.parado ? null : paraOrigem(z.edl, Math.max(a, b - 5e-4))
  let fim = f && cabe && f.video === o.video && f.s > o.s ? f.s + 5e-4 : o.s + (z.parado ? b - a : z.durOrigem)
  // sobra de arredondamento: arrastar dez vezes não encurta o item
  if (Math.abs(fim - o.s - z.durOrigem) < 0.005) fim = o.s + z.durOrigem
  // pedaço copiado: sem dizer em qual está, o item cairia na primeira cópia
  const primeira = paraFinal(z.edl, o.video, o.s)
  return { a, b, video: o.video, inicio: r3(o.s), fim: r3(fim), ...(primeira === null || Math.abs(primeira - a) > 0.05 ? { trecho: o.trecho } : {}) }
}
/** O item inteiro vai para `x`. Perto do fim de um vídeo ele encosta em vez de encolher, e pula para o próximo ao passar da metade. */
export function moverPara(z: BaseArrasto, x: number): Alvo | null {
  const D = z.b - z.a, cs = z.seguidos
  if (!cs.length) return null
  x = prender(x, 0, z.edl.total_final - 0.05)
  let k = noSeguido(cs, x)
  let cabe = true
  if (!z.parado && x + D > cs[k].b + 0.002) {
    if (x + D / 2 > cs[k].b && k + 1 < cs.length) x = cs[++k].a
    else x = Math.max(cs[k].a, cs[k].b - D)
    cabe = x + D <= cs[k].b + 0.002
  }
  return naOrigem(z, x, x + D, cabe)
}
/** Pôr algo novo perto do fim do pedaço: se não couber inteiro dali para a frente, recua o começo. null = cabe onde está. */
export function recuar(edl: Edl, o: { video: string; inicio: number; trecho?: string | null }, dur: number): Alvo | null {
  const cs = seguidos(pedacosFinais(edl)), t = paraFinal(edl, o.video, o.inicio, o.trecho) ?? finalMaisPerto(edl, o.video, o.inicio)
  let k = noSeguido(cs, t)
  if (k > 0 && cs[k].video !== o.video) k--          // bem na emenda: o ponto é do pedaço que acaba ali
  const c = cs[k]
  if (!c || t + dur <= c.b + 0.002) return null
  const a = Math.max(c.a, c.b - dur)
  return t - a < 0.02 ? null : naOrigem({ edl, seguidos: cs, a, b: c.b, k: 1, durOrigem: dur, parado: false }, a, c.b, true)
}
export function limitesAparar(z: BaseArrasto): [number, number] {
  const c = z.seguidos[noSeguido(z.seguidos, z.a)]
  return c ? [Math.min(c.a, z.a), z.parado ? Infinity : Math.max(c.b, z.b)] : [z.a, z.b]
}
export const apararPara = (z: BaseArrasto, a: number, b: number) => naOrigem(z, a, b, true)

// ------------------------------------------------------------------ narração
export const MENOR_NARRACAO = 0.2
type Narracao = Lugar & { comeco?: number }
/** Até onde as pontas vão: a gravação não começa antes do começo dela nem passa do fim do arquivo (sem saber o tamanho dele, não estica). */
export function limitesNarracao(edl: Edl, i: Narracao, durArquivo?: number): [number, number] | null {
  const j = janelaDaNarracao(edl, i)
  if (!j) return null
  const c = i.comeco ?? 0
  return [Math.max(0, j[0] - c), Math.min(edl.total_final, j[0] + Math.max(i.dur ?? 0, (durArquivo ?? 0) - c))]
}
/** Aparar a gravação, no tempo final. O começo muda onde ela entra, de que segundo dela toca e quanto dura; o fim, só quanto dura. */
export function apararNarracao(edl: Edl, i: Narracao, ponta: 'ini' | 'fim', x: number, durArquivo?: number): { linha?: number; comeco?: number; dur: number } | null {
  const j = janelaDaNarracao(edl, i), lim = limitesNarracao(edl, i, durArquivo)
  if (!j || !lim) return null
  if (ponta === 'fim') return { dur: r3(prender(x, j[0] + MENOR_NARRACAO, lim[1]) - j[0]) }
  const linha = r3(finalParaMontado(edl, prender(x, lim[0], j[1] - MENOR_NARRACAO)))
  // onde ela entra de verdade (dentro de um replay, só a primeira vez vale): a fala continua no mesmo instante do vídeo
  const comeco = Math.max(0, (i.comeco ?? 0) + montadoParaFinal(edl, linha) - j[0]), andou = comeco - (i.comeco ?? 0)
  return { linha, comeco: r3(comeco), dur: r3(Math.max(MENOR_NARRACAO, (i.dur ?? j[1] - j[0]) - andou)) }
}

/** Ponta do pedaço de vídeo: tirar segue o que está na tela; devolver vai até onde o arquivo (ou o pedaço vizinho) deixa. */
export function pontaDoPedaco(p: Projeto, edl: Edl, bl: Bloco, ponta: 'ini' | 'fim', x: number): { valor: number; delta: number } | null {
  const t = p.trechos.find((y) => y.id === bl.trecho), v = p.videos.find((y) => y.id === bl.video)
  if (!t || !v) return null
  const outros = p.trechos.filter((y) => y.video === t.video && y.id !== t.id)
  if (ponta === 'ini') {
    if (x > bl.a) { const o = paraOrigem(edl, Math.min(x, bl.b - 0.01)); const s = Math.min(o?.s ?? t.inicio, t.fim - MENOR_PEDACO); return { valor: r3(Math.max(s, t.inicio)), delta: t.inicio - s } }
    const chao = Math.max(0, ...outros.filter((y) => y.fim <= t.inicio + 0.002).map((y) => y.fim))
    const s = Math.max(chao, t.inicio - (bl.a - x))
    return { valor: r3(s), delta: t.inicio - s }
  }
  if (x < bl.b) { const o = paraOrigem(edl, Math.max(x, bl.a)); const s = Math.max(o?.s ?? t.fim, t.inicio + MENOR_PEDACO); return { valor: r3(Math.min(s, t.fim)), delta: s - t.fim } }
  const teto = Math.min(v.dur, ...outros.filter((y) => y.inicio >= t.fim - 0.002).map((y) => y.inicio))
  const s = Math.min(teto, t.fim + x - bl.b)
  return { valor: r3(s), delta: s - t.fim }
}

// ------------------------------------------------------------------ emendas "Cortado 12 s"
export interface MarcaCorte { chave: string; x: number; w: number; curta: boolean; cortes: { video: string; inicio: number; fim: number; final: number }[] }
export const idCortado = (c: { video: string; inicio: number }) => `cortado-${c.video}-${c.inicio.toFixed(2)}`
/** Marca com texto onde há espaço, só a tesoura onde não há, e uma só ("3") quando ficam coladas. */
export function marcasDeCorte(p: Projeto, edl: Edl, pxs: number, largTexto: number, largCurta: number): MarcaCorte[] {
  const cs = cortados(p, edl), total = edl.total_final * pxs
  const x = cs.map((c) => c.final * pxs)
  const out: MarcaCorte[] = []
  let fim = -Infinity
  cs.forEach((c, i) => {
    const folga = Math.min(x[i] - (x[i - 1] ?? -1e9), (x[i + 1] ?? 1e9) - x[i])
    const curta = folga < largTexto + 6, w = curta ? largCurta : largTexto
    let e = prender(x[i] - w / 2, 0, Math.max(total - w, 0))
    if (e < fim + 2) {
      if (fim + 2 - e > largCurta + 4) { const u = out[out.length - 1]; u.cortes.push(c); u.curta = true; return }
      e = fim + 2
    }
    out.push({ chave: `cortado:${idCortado(c)}`, x: e, w, curta, cortes: [c] })
    fim = e + w
  })
  return out
}
