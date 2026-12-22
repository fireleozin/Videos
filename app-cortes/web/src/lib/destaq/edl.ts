// As contas do tempo do Destaq Cut, iguais às de cortes_app/destaq/tempo.py. As duas são conferidas pelos mesmos casos
// (tests/dados/destaq/tempo.json; ver testes/destaq/tempo.mjs).
//   origem   {video, s}: como tudo é guardado
//   montado  o vídeo já cortado, antes de velocidade e replay: é o relógio do .ass
//   final    o do vídeo pronto: agulha, régua e música
import type { Fala, Item, MusicaProj, Palavra, Passada, PecaMontagem, Projeto, Tempo } from '../../api/tiposDestaq.ts'

/** Arredonda com o meio para o par, como o round() do Python (0,5 → 0; 1,5 → 2; 2,5 → 2). */
export function meioPar(x: number): number {
  const b = Math.floor(x), d = x - b
  return d < 0.5 ? b : d > 0.5 ? b + 1 : b % 2 === 0 ? b : b + 1
}
/** O round(v, casas) do Python: exato no número guardado e, no empate, para o par. */
export function rn(v: number, casas: number): number {
  const m = v * 2 ** (casas + 1)
  if (Number.isInteger(m) && m % 2 !== 0) return meioPar(v * 10 ** casas) / 10 ** casas
  return Number(v.toFixed(casas))
}
export const naGrade = (v: number, fps: number) => meioPar(v * fps) / fps

// A conta é toda em QUADROS inteiros, contados do começo de cada trecho; segundo só na entrada e na saída. Mudou no tempo.py,
// muda aqui: mesmos nomes, mesma ordem (trechos → riscos e pausas cortadas → quadros parados → velocidade → pausa acelerada →
// replay).
const MINIMO_S = 0.06              // sobra menor que isso não fica
/** Silêncio que fica depois da fala e antes da próxima, dentro da pausa (s). */
export const FOLGA_DEPOIS = 0.15
export const FOLGA_ANTES = 0.2
const PAUSA_ACELERAR_MIN = 0.3
const VEL_FAIXA = [0.25, 16], VEL_PAUSA = [1.25, 16], VEL_REPLAY = [0.5, 1], PARADO_FAIXA = [0.3, 10], REPLAY_FAIXA = [0.3, 6]
const REPLAY_VEZES = 4, VEL_DUR_MIN = 0.1, RAMPA_PASSO_S = 0.2, RAMPA_MIN_S = 0.1

type Faixa = [number, number]
const prender = (v: number, [lo, hi]: number[]) => Math.min(Math.max(v, lo), hi)
const quadro = (v: number, fps: number) => meioPar(v * fps)

/** O ouvido do app às vezes estica a palavra por cima do silêncio: limita ao plausível. */
const fimReal = (p: Palavra) => Math.min(p[1], p[0] + Math.max(0.5, 0.09 * [...p[2]].length))

/** Miolo das pausas de um vídeo de `dur` segundos, já com a folga perto das falas; o silêncio do começo e do fim conta. Com
 *  menos de 3 palavras é cena sem fala (estrada): não tem pausa. */
export function pausasDaFala(palavras: Palavra[], minimo: number, dur: number): { inicio: number; fim: number }[] {
  const ws = [...palavras].sort((a, b) => a[0] - b[0]), out: { inicio: number; fim: number }[] = []
  if (ws.length < 3) return out
  let fala: number | null = null
  for (let i = 0; i <= ws.length; i++) {
    const w = ws[i] as Palavra | undefined, ini = w ? w[0] : dur, a = fala ?? 0
    if (ini - a >= minimo) {
      const x = fala === null ? a : a + FOLGA_DEPOIS, y = w ? ini - FOLGA_ANTES : ini
      if (y > x) out.push({ inicio: rn(x, 3), fim: rn(y, 3) })
    }
    if (w) fala = Math.max(fala ?? 0, fimReal(w))
  }
  return out
}

export interface OpcoesEdl { fala?: Fala | null; /** sem isto, `projeto.fps`; sem ele, 30 */ fps?: number; /** a conta que veio do servidor: vale no lugar da daqui */ tempo?: Tempo | null }

export interface Edl extends Tempo { /** pausas do projeto, com o jeito que vale em cada uma */ pausas: PausaEdl[] }
export interface PausaEdl { video: string; inicio: number; fim: number; jeito: 'manter' | 'acelerar' | 'cortar' }

function pausasDoProjeto(p: Projeto, fala: Fala | null | undefined): PausaEdl[] {
  const out: PausaEdl[] = [], minimo = Math.max(p.pausas.minimo_s, 0.4)
  for (const v of p.videos) {
    const f = fala?.[v.id]
    if (!f) continue
    // ainda ouvindo: o que vem depois de onde ele parou não é silêncio
    for (const x of pausasDaFala(f.frases.flatMap((q) => q.palavras), minimo, f.estado === 'ouvindo' ? Math.min(f.ate_s, v.dur) : v.dur)) {
      let jeito = p.pausas.jeito
      // vale a última exceção que cobre metade ou mais da menor das duas faixas
      for (const e of p.pausas.excecoes) {
        if (e.video !== v.id || e.fim <= e.inicio) continue
        if (Math.min(e.fim, x.fim) - Math.max(e.inicio, x.inicio) >= 0.5 * Math.min(e.fim - e.inicio, x.fim - x.inicio)) jeito = e.jeito
      }
      out.push({ video: v.id, ...x, jeito })
    }
  }
  return out
}

/** O que sai de verdade numa palavra riscada: a emenda no ponto mais quieto (gravada pelo app) ou, sem ela, as bordas da palavra. */
export function faixaDoRisco(r: { inicio: number; fim: number; emenda?: [number, number] | null }): Faixa {
  const e = r.emenda
  return e && e.length === 2 && e[0] < e[1] && Math.abs(e[0] - r.inicio) <= 0.4 && Math.abs(e[1] - r.fim) <= 0.4 ? [e[0], e[1]] : [r.inicio, r.fim]
}

// ------------------------------------------------------------------ montagem (em quadros)
/** ["video", do quadro, ao quadro] ou ["parado", no quadro, quantos quadros] */
type Parte = [que: 'video' | 'parado', x: number, y: number]
interface TrechoEmQuadros { id: string; video: string; a: number; partes: Parte[] }
interface NaLinha { t: TrechoEmQuadros; que: Parte[0]; x: number; y: number; em: number }

function subtrair(rel: Faixa[], s0: number, s1: number, minimo: number): Faixa[] {
  const out: Faixa[] = []
  for (const [x, y] of rel) {
    if (s1 <= x || s0 >= y || s1 <= s0) { out.push([x, y]); continue }
    for (const [a, b] of [[x, Math.min(y, s0)], [Math.max(x, s1), y]] as Faixa[]) if (b - a >= minimo) out.push([a, b])
  }
  return out
}
function montar(p: Projeto, pausas: PausaEdl[], fps: number): TrechoEmQuadros[] {
  const minimo = Math.max(2, Math.ceil(MINIMO_S * fps - 1e-9)), out: TrechoEmQuadros[] = []
  const riscos = p.riscos.filter((r) => r.ligado !== false && r.fim > r.inicio).sort((x, y) => x.inicio - y.inicio || x.fim - y.fim)
  for (const t of p.trechos) {
    const v = p.videos.find((x) => x.id === t.video)
    if (!v) continue
    const a = Math.max(0, t.inicio), b = v.dur ? Math.min(t.fim, v.dur) : t.fim, n = quadro(b - a, fps)
    if (b <= a || n < minimo) continue
    let rel: Faixa[] = [[0, n]]
    const fora = riscos.filter((r) => r.video === t.video).map(faixaDoRisco)
    for (const x of pausas) if (x.jeito === 'cortar' && x.video === t.video) fora.push([x.inicio, x.fim])
    for (const [x, y] of fora) if (y > a && x < b) rel = subtrair(rel, quadro(Math.max(x - a, 0), fps), quadro(Math.min(y - a, b - a), fps), minimo)
    if (rel.length) out.push({ id: t.id, video: t.video, a, partes: rel.map(([x, y]): Parte => ['video', x, y]) })
  }
  for (const i of p.itens) if (i.ligado !== false) parar(out, i, fps, minimo)
  return out
}
/** Põe o quadro parado do item (congelar que acrescenta, ou "to be continued") dentro do trecho dele. */
function parar(trechos: TrechoEmQuadros[], i: Item, fps: number, minimo: number) {
  if (!poeParado(i)) return
  const d = i.fim > i.inicio ? i.fim - i.inicio : i.tipo === 'continua' ? 3 : 1, n = quadro(prender(d, PARADO_FAIXA), fps)
  const meus = trechos.filter((t) => t.video === i.video && (!i.trecho || i.trecho === t.id))
  for (const noFim of [false, true]) {          // primeiro quem contém o instante; senão, quem termina nele
    for (const t of meus) {
      let f = quadro(i.inicio - t.a, fps)
      for (let j = 0; j < t.partes.length; j++) {
        const [que, x, y] = t.partes[j]
        if (que !== 'video' || !(noFim ? f === y : x <= f && f < y)) continue
        if (noFim && t.partes.slice(j + 1).some((q) => q[0] === 'video')) continue
        f = f - x < minimo ? x : y - f < minimo ? y : f        // nunca deixa lasca
        const novo = ([['video', x, f], ['video', f, y]] as Parte[]).filter((q) => q[2] > q[1])
        novo.splice(f > x ? 1 : 0, 0, ['parado', f, n])
        t.partes.splice(j, 1, ...novo)
        return
      }
    }
  }
}

// ------------------------------------------------------------------ passadas (em quadros do montado)
/** Onde [ini, fim] da origem aparece no montado. Cada instante vale só na PRIMEIRA vez (ou só no trecho pedido); `todas`: em
 *  todas as cópias. */
function faixasNoMontado(linha: NaLinha[], video: string, ini: number, fim: number, fps: number, trecho: string | null | undefined, todas = false): Faixa[] {
  const out: Faixa[] = [], coberto: Faixa[] = []
  for (const { t, que, x, y, em } of linha) {
    if (que !== 'video' || t.video !== video || (trecho && trecho !== t.id)) continue
    const q0 = Math.max(x, quadro(ini - t.a, fps)), q1 = Math.min(y, quadro(fim - t.a, fps))
    if (q1 <= q0) continue
    let novos: Faixa[] = [[q0, q1]]
    if (!todas) {
      for (const [c0, c1] of coberto) novos = subtrair(novos, quadro(c0 - t.a, fps), quadro(c1 - t.a, fps), 1)
      coberto.push([t.a + q0 / fps, t.a + q1 / fps])
    }
    for (const [a, b] of novos) out.push([em + a - x, em + b - x])
  }
  const juntas: Faixa[] = []
  for (const [x, y] of out.sort((a, b) => a[0] - b[0] || a[1] - b[1])) {
    const u = juntas[juntas.length - 1]
    if (u && x <= u[1]) u[1] = Math.max(u[1], y)
    else if (y > x) juntas.push([x, y])
  }
  return juntas
}
type ComVel = [x: number, y: number, vel: number]
/** A velocidade entra e sai em três degraus, se couber. */
function comRampa(x: number, y: number, v: number, fps: number): ComVel[] {
  const passo = Math.min(quadro(RAMPA_PASSO_S, fps), Math.floor((y - x) / 9))
  if (passo < quadro(RAMPA_MIN_S, fps)) return [[x, y, v]]
  const degraus = [1, 2, 3].map((j) => rn(v ** (j / 4), 4))
  return [
    ...[0, 1, 2].map((j): ComVel => [x + j * passo, x + (j + 1) * passo, degraus[j]]), [x + 3 * passo, y - 3 * passo, v],
    ...[0, 1, 2].map((j): ComVel => [y - (3 - j) * passo, y - (2 - j) * passo, degraus[2 - j]]),
  ]
}
function fazerPassadas(p: Projeto, linha: NaLinha[], pausas: PausaEdl[], total: number, fps: number): [x: number, y: number, vel: number, quadros: number][] {
  const escolhidas: [...ComVel, boolean][] = [], replays: ComVel[] = []
  for (const i of p.itens) {
    if (i.ligado === false || (i.tipo !== 'velocidade' && i.tipo !== 'replay') || i.fim <= i.inicio) continue
    const fx = faixasNoMontado(linha, i.video, i.inicio, i.fim, fps, i.trecho)
    if (i.tipo === 'replay') {
      if (!fx.length || fx[0][1] - fx[0][0] < quadro(REPLAY_FAIXA[0], fps)) continue
      const [x0, y] = fx[0], x = Math.max(x0, y - quadro(REPLAY_FAIXA[1], fps)), vezes = prender(Math.trunc(i.vezes ?? 1), [1, REPLAY_VEZES])
      for (let k = 0; k < vezes; k++) replays.push([x, y, prender(i.velocidade ?? 0.7, VEL_REPLAY)])
      continue
    }
    const v = prender(i.velocidade ?? 0.5, VEL_FAIXA)
    if (Math.abs(v - 1) >= 0.02) for (const [x, y] of fx) escolhidas.push([x, y, v, i.rampa === true])
  }
  const faixas: ComVel[] = []
  let ate = 0
  for (const [x0, y, v, rampa] of escolhidas.sort((a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2] || Number(a[3]) - Number(b[3]))) {      // uma por cima da outra: a de antes manda
    const x = Math.max(x0, ate)
    if (y - x < Math.max(quadro(VEL_DUR_MIN, fps), 1)) continue
    faixas.push(...(rampa ? comRampa(x, y, v, fps) : [[x, y, v] as ComVel]))
    ate = y
  }
  const ocupado = faixas.map(([x, y]): Faixa => [x, y]), velPausa = prender(p.pausas.velocidade ?? 3, VEL_PAUSA)
  for (const q of pausas) {
    if (q.jeito !== 'acelerar') continue
    let fx = faixasNoMontado(linha, q.video, q.inicio, q.fim, fps, null, true)
    for (const [o0, o1] of ocupado) fx = subtrair(fx, o0, o1, 1)
    for (const [x, y] of fx) if (y - x >= quadro(PAUSA_ACELERAR_MIN, fps)) faixas.push([x, y, velPausa])
  }
  const pontos = [...new Set([0, total, ...faixas.flatMap(([x, y]) => [x, y]), ...replays.map((r) => r[1])])].sort((a, b) => a - b)
  const out: [number, number, number, number][] = []
  for (let k = 0; k + 1 < pontos.length; k++) {
    const x = pontos[k], y = pontos[k + 1], v = faixas.find(([a, b]) => a <= x && y <= b)?.[2] ?? 1
    out.push([x, y, v, Math.max(1, meioPar((y - x) / v))])
    for (const [a, b, r] of replays) if (b === y) out.push([a, b, r, Math.max(1, meioPar((b - a) / r))])
  }
  return out
}

export function montarEdl(p: Projeto, o: OpcoesEdl = {}): Edl {
  const pausas = pausasDoProjeto(p, o.fala)
  if (o.tempo) return { ...o.tempo, pausas }
  const fps = o.fps ?? p.fps ?? 30, seg = (n: number) => rn(n / fps, 6)
  const linha: NaLinha[] = [], montagem: PecaMontagem[] = [], passadas: Passada[] = []
  let total = 0, fim = 0
  for (const t of montar(p, pausas, fps)) for (const [que, x, y] of t.partes) {
    const parado = que === 'parado'
    linha.push({ t, que, x, y, em: total })
    montagem.push({ trecho: t.id, video: t.video, ini: rn(t.a + x / fps, 6), fim: rn(t.a + (parado ? x : y) / fps, 6), em: seg(total), ...(parado ? { parado: seg(y) } : {}) })
    total += parado ? y : y - x
  }
  if (total) for (const [x, y, vel, n] of fazerPassadas(p, linha, pausas, total, fps)) {
    passadas.push({ de: seg(x), ate: seg(y), vel, em: seg(fim) })
    fim += n
  }
  return { fps, montagem, passadas, total_montado: seg(total), total_final: seg(fim), pausas }
}

// ------------------------------------------------------------------ de um relógio para o outro
const TOL = 1e-6
/** Segundo da origem → montado (a primeira vez que aparece). null = foi cortado. Com `trecho`, só naquela cópia do pedaço. */
export function paraMontado(e: Tempo, video: string, s: number, trecho?: string | null): number | null {
  for (let k = 0; k < e.montagem.length; k++) {
    const m = e.montagem[k]
    if (m.parado || m.video !== video || (trecho && m.trecho !== trecho)) continue
    if ((m.ini - TOL <= s && s < m.fim - TOL) || (k === e.montagem.length - 1 && Math.abs(s - m.fim) <= TOL)) return rn(m.em + Math.max(0, s - m.ini), 6)
  }
  return null
}
/** Onde a passada acaba no final. Ela dura quadros inteiros: não é exatamente (ate − de) / vel. */
const fimDa = (e: Tempo, k: number) => e.passadas[k + 1]?.em ?? e.total_final
/** Montado → final (a primeira vez que o instante aparece; a repetição do replay não conta). */
export function montadoParaFinal(e: Tempo, montado: number): number {
  let alto = 0, ultimo = 0
  for (let k = 0; k < e.passadas.length; k++) {
    const p = e.passadas[k]
    if (p.de < alto - TOL) continue
    alto = p.ate
    ultimo = fimDa(e, k)
    if (montado < p.ate - TOL) return rn(p.em + (Math.max(montado - p.de, 0) / (p.ate - p.de)) * (ultimo - p.em), 6)
  }
  return rn(ultimo, 6)
}
/** Final → montado. Fora do vídeo, a ponta mais perto. */
export function finalParaMontado(e: Tempo, final: number): number {
  let a = 0, b = e.passadas.length - 1, k = 0
  while (a <= b) { const m = (a + b) >> 1; if (e.passadas[m].em <= final + TOL) { k = m; a = m + 1 } else b = m - 1 }
  const p = e.passadas[k]
  return p ? p.de + Math.min(Math.max(final - p.em, 0) / (fimDa(e, k) - p.em), 1) * (p.ate - p.de) : 0
}
export function montadoParaOrigem(e: Tempo, montado: number): { video: string; s: number; trecho: string } | null {
  let a = 0, b = e.montagem.length - 1, r = 0
  while (a <= b) { const m = (a + b) >> 1; if (e.montagem[m].em <= montado + TOL) { r = m; a = m + 1 } else b = m - 1 }
  // na emenda, a mesma conta do Python: o fim da peça é em + duração (arredondada), e não o `em` da seguinte
  for (r = Math.max(0, r - 1); r < e.montagem.length - 1; r++) { const x = e.montagem[r]; if (montado < x.em + (x.parado || x.fim - x.ini) - TOL) break }
  const m = e.montagem[r]
  return m ? { video: m.video, s: rn(m.parado ? m.ini : Math.min(m.ini + Math.max(0, montado - m.em), m.fim), 6), trecho: m.trecho } : null
}
/** No quadro parado, o instante dele; no fim, o último instante; fora do vídeo, null. */
export const paraOrigem = (e: Tempo, final: number) =>
  (e.passadas.length && final >= -TOL && final <= e.total_final + TOL ? montadoParaOrigem(e, finalParaMontado(e, final)) : null)
/** Origem → final. null = foi cortado. */
export function paraFinal(e: Tempo, video: string, s: number, trecho?: string | null): number | null {
  const m = paraMontado(e, video, s, trecho)
  return m === null ? null : montadoParaFinal(e, m)
}

/** O pedaço que ficou mais perto de um instante cortado: serve para a agulha não se perder ao clicar numa coisa cortada. */
export function finalMaisPerto(e: Tempo, video: string, s: number): number {
  const x = paraFinal(e, video, s)
  if (x !== null) return x
  let melhor = 0, dist = Infinity
  for (const m of e.montagem) {
    if (m.video !== video || m.parado) continue
    const d = s < m.ini ? m.ini - s : s - m.fim
    if (d < dist) { dist = d; melhor = montadoParaFinal(e, s < m.ini ? m.em : m.em + m.fim - m.ini - 0.001) }
  }
  return melhor
}

/** Um lugar do projeto: item, música, pedaço ou intervalo. */
export interface Lugar {
  video?: string; inicio?: number; fim?: number; trecho?: string | null; video_fim?: string; inteiro?: boolean; linha?: number | null; dur?: number; tipo?: string; acrescenta?: boolean
}
/** Põe um quadro parado a mais no vídeo: congelar com `acrescenta`, ou "to be continued" sem `acrescenta: false`. */
export const poeParado = (x: { tipo?: string; acrescenta?: boolean }) => (x.tipo === 'congelar' && x.acrescenta === true) || (x.tipo === 'continua' && x.acrescenta !== false)
/** Preso a um intervalo de um vídeo só: dá para arrastar e aparar. "O vídeo todo", narração e música de um vídeo a outro não. */
export const temLugar = <T extends Lugar>(x: T): x is T & { video: string; inicio: number; fim: number } =>
  !x.inteiro && (x.linha ?? null) === null && !x.video_fim && x.video !== undefined && x.inicio !== undefined && x.fim !== undefined
/** Começo e fim de alguma coisa no montado. null = nada dela aparece (o pedaço foi cortado). */
export function janelaMontada(e: Tempo, x: Lugar): Faixa | null {
  if (x.inteiro) return e.total_montado > 0 ? [0, e.total_montado] : null
  if (x.linha !== undefined && x.linha !== null) {
    const j = janelaDaNarracao(e, x)
    return j && [x.linha, finalParaMontado(e, j[1])]
  }
  const { video, inicio, fim } = x
  if (video === undefined || inicio === undefined || fim === undefined) return null
  if (x.video_fim && x.video_fim !== video) return ateOutroVideo(e, video, inicio, x.video_fim, fim)
  if (poeParado(x)) {        // o lugar dele é o quadro parado que ele pôs, não a cena que vem depois
    const m = e.montagem.find((k) => k.parado && k.video === video && (!x.trecho || k.trecho === x.trecho) && Math.abs(k.ini - inicio) < 0.08)
    return m ? [m.em, m.em + m.parado!] : null
  }
  if (x.tipo === 'transicao' && x.trecho) {            // fica onde o pedaço começa, mesmo que ele tenha sido aparado depois
    const m = e.montagem.find((k) => k.trecho === x.trecho)
    return m ? [m.em, Math.min(m.em + fim - inicio, e.total_montado)] : null
  }
  let a: number | null = null, b = 0
  for (const m of e.montagem) {
    if (m.video !== video || m.parado || (x.trecho && m.trecho !== x.trecho)) continue
    const i = Math.max(m.ini, inicio), f = Math.min(m.fim, fim)
    if (f - i <= 0.001) { if (a !== null && !x.trecho) break; continue }
    const de = m.em + i - m.ini
    // cópia do mesmo pedaço mais à frente: o item fica na primeira
    if (a !== null && de > b + 0.6) break
    if (a === null) a = de
    b = m.em + f - m.ini
  }
  return a === null || b - a < 0.02 ? null : [a, b]
}
/** Música que começa num vídeo e acaba em outro: da primeira cena que ficou depois do começo à última antes do fim. */
function ateOutroVideo(e: Tempo, video: string, inicio: number, videoFim: string, fim: number): Faixa | null {
  let a: number | null = null, b: number | null = null, s0 = Infinity, s1 = -Infinity
  for (const m of e.montagem) {
    if (m.parado) continue
    if (m.video === video && m.fim > inicio + 0.001 && Math.max(m.ini, inicio) < s0) { s0 = Math.max(m.ini, inicio); a = m.em + s0 - m.ini }
    if (m.video === videoFim && m.ini < fim - 0.001 && Math.min(m.fim, fim) > s1) { s1 = Math.min(m.fim, fim); b = m.em + s1 - m.ini }
  }
  return a === null || b === null || b - a < 0.02 ? null : [a, b]
}
/** Narração no vídeo FINAL. Ela começa no ponto `linha` do montado e toca sempre em velocidade normal, mesmo por cima de cena
 *  ou pausa acelerada: dura o que a gravação dura, sem passar do fim do vídeo. */
export function janelaDaNarracao(e: Tempo, i: Lugar): Faixa | null {
  const a = montadoParaFinal(e, i.linha ?? 0), b = Math.min(a + (i.dur ?? (i.fim ?? 0) - (i.inicio ?? 0)), e.total_final)
  return b - a < 0.02 ? null : [a, b]
}
/** Onde uma palavra da narração (segundo `t` da gravação) cai no vídeo final. null = ficou fora (pulada no começo ou depois do fim). */
export function palavraDaNarracao(e: Tempo, i: Lugar & { comeco?: number }, t: number): number | null {
  const j = janelaDaNarracao(e, i), x = j && j[0] + t - (i.comeco ?? 0)
  return j && x !== null && x >= j[0] - TOL && x < j[1] - TOL ? Math.max(x, j[0]) : null
}
/** Começo e fim de alguma coisa no vídeo final. */
export function janelaFinal(e: Tempo, x: Lugar): Faixa | null {
  if (x.inteiro) return e.total_final > 0 ? [0, e.total_final] : null
  if (x.linha !== undefined && x.linha !== null) return janelaDaNarracao(e, x)
  const j = janelaMontada(e, x)
  if (!j) return null
  const a = montadoParaFinal(e, j[0])
  return [a, Math.max(a + 0.02, montadoParaFinal(e, j[1] - 0.001))]
}
export const janelaDoItem = (e: Tempo, i: Item): Faixa | null => janelaFinal(e, i)
export const janelaDaMusica = (e: Tempo, m: MusicaProj): Faixa | null => janelaFinal(e, m)

/** O vídeo final em pedaços seguidos de um arquivo só: o que o player toca. */
export interface PedacoFinal { video: string; trecho: string; ini: number; fim: number; vel: number; montado: number; em: number; dur: number; parado: boolean }
export function pedacosFinais(e: Tempo): PedacoFinal[] {
  const out: PedacoFinal[] = []
  for (let k = 0; k < e.passadas.length; k++) {
    // a passada dura quadros inteiros: `por` é quanto cada segundo do montado ocupa no final
    const p = e.passadas[k], por = (fimDa(e, k) - p.em) / (p.ate - p.de)
    for (const m of e.montagem) {
      const dm = m.parado ?? m.fim - m.ini
      const a = Math.max(p.de, m.em), b = Math.min(p.ate, m.em + dm)
      if (b - a <= 0.001) continue
      out.push({
        video: m.video, trecho: m.trecho, ini: m.parado ? m.ini : m.ini + a - m.em, fim: m.parado ? m.ini : m.ini + b - m.em,
        vel: p.vel, montado: a, em: p.em + (a - p.de) * por, dur: (b - a) * por, parado: !!m.parado,
      })
    }
  }
  return out
}

/** O que foi tirado de cada vídeo (para mostrar "Cortado: 12 s [Devolver]"), com o ponto do vídeo final onde a emenda ficou. */
export interface Cortado { video: string; inicio: number; fim: number; final: number }
export function cortados(p: Projeto, e: Tempo): Cortado[] {
  const out: Cortado[] = []
  for (const v of p.videos) {
    let livre: Faixa[] = [[0, v.dur]]
    for (const t of p.trechos) if (t.video === v.id) livre = subtrair(livre, t.inicio, t.fim, 0.04)
    for (const [a, b] of livre) if (b - a >= 0.1) out.push({ video: v.id, inicio: a, fim: b, final: finalMaisPerto(e, v.id, (a + b) / 2) })
  }
  return out.sort((a, b) => a.final - b.final)
}
