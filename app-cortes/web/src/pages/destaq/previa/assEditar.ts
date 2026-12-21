// Acha e muda, no .ass que a prévia mostra, o texto que a pessoa está arrastando: assim ele acompanha o dedo desenhado
// pela mesma libass, com a fonte e o contorno de verdade.
export interface LinhaAss { i: number; ini: number; fim: number; estilo: string; crua: string; texto: string }

const segundos = (t: string) => t.split(':').reduce((s, x) => s * 60 + Number(x), 0)
const R = /^Dialogue:\s*\d+,([^,]+),([^,]+),([^,]*),[^,]*,[^,]*,[^,]*,[^,]*,[^,]*,(.*)$/
const so = (t: string) => t.normalize('NFD').replace(/[^\p{L}\p{N}$%]/gu, '').toLowerCase()

export function linhasDoAss(ass: string): LinhaAss[] {
  const out: LinhaAss[] = []
  ass.split('\n').forEach((crua, i) => {
    const m = R.exec(crua)
    if (!m) return
    const desenho = /\\p[1-9]/.test(m[4])
    out.push({ i, ini: segundos(m[1]), fim: segundos(m[2]), estilo: m[3].trim(), crua, texto: desenho ? '' : so(m[4].replace(/\{[^}]*\}/g, '').replace(/\\[Nnh]/g, ' ')) })
  })
  return out
}

/** Índices das linhas do texto `texto` que aparece em [a, b] (montado), com o que anda junto dele (caixa, sombra). */
export function linhasDoTexto(ls: LinhaAss[], texto: string, a: number, b: number): Set<number> {
  const alvo = so(texto)
  const perto = (l: LinhaAss) => Math.min(l.fim, b) - Math.max(l.ini, a) > Math.min(0.3, (b - a) / 2) && Math.abs(l.ini - a) < 0.35
  const achadas = alvo ? ls.filter((l) => l.texto === alvo && perto(l)) : []
  const x = achadas[0]
  if (!x) return new Set()
  return new Set(ls.filter((l) => Math.abs(l.ini - x.ini) < 0.03 && Math.abs(l.fim - x.fim) < 0.03 && /\\(pos|move)\(/.test(l.crua) && (l.texto === alvo || l.texto === '')).map((l) => l.i))
}

export function posDaLinha(crua: string): [number, number] | null {
  const m = /\\(?:pos|move)\(([-\d.]+),([-\d.]+)/.exec(crua)
  return m ? [Number(m[1]), Number(m[2])] : null
}
/** `dx`, `dy` em px do roteiro; `escala` do tamanho da letra. */
export function moverLinha(crua: string, dx: number, dy: number, escala: number): string {
  const n = (v: number) => String(Math.round(v * 10) / 10)
  return crua
    .replace(/\\pos\(([-\d.]+),([-\d.]+)\)/g, (_m, x, y) => `\\pos(${n(Number(x) + dx)},${n(Number(y) + dy)})`)
    .replace(/\\move\(([-\d.]+),([-\d.]+),([-\d.]+),([-\d.]+)/g, (_m, x, y, x2, y2) => `\\move(${n(Number(x) + dx)},${n(Number(y) + dy)},${n(Number(x2) + dx)},${n(Number(y2) + dy)}`)
    .replace(/\\fs(\d+(?:\.\d+)?)/g, (_m, v) => `\\fs${n(Number(v) * escala)}`)
}
/** O .ass com as linhas mudadas. `soEm` deixa só o que aparece nesse instante (leve o bastante para trocar a cada quadro). */
export function assMexido(ass: string, ls: LinhaAss[], quais: Set<number>, dx: number, dy: number, escala: number, soEm?: number): string {
  const linhas = ass.split('\n')
  if (soEm === undefined) return linhas.map((l, i) => (quais.has(i) ? moverLinha(l, dx, dy, escala) : l)).join('\n')
  const fora = new Set(ls.filter((l) => soEm < l.ini || soEm >= l.fim).map((l) => l.i))
  return linhas.flatMap((l, i) => (fora.has(i) ? [] : [quais.has(i) ? moverLinha(l, dx, dy, escala) : l])).join('\n')
}
export function playRes(ass: string): [number, number] {
  const n = (r: RegExp, p: number) => Number(r.exec(ass)?.[1] ?? p)
  return [n(/^PlayResX:\s*(\d+)/m, 1080), n(/^PlayResY:\s*(\d+)/m, 1920)]
}

export interface LetraAss { x: number; y: number; tam: number; fonte: string; linhas: string[]; an: number }
/** Onde e com que letra uma linha é desenhada (o bastante para saber a área que ela ocupa). */
export function letraDaLinha(ass: string, crua: string): LetraAss | null {
  const m = R.exec(crua), pos = posDaLinha(crua)
  if (!m || !pos) return null
  const e = [...ass.matchAll(/^Style:\s*(.+)$/gm)].map((x) => x[1].split(',')).find((c) => c[0].trim() === m[3].trim())
  const num = (r: RegExp, p: number) => Number(r.exec(crua)?.[1] ?? p)
  return {
    x: pos[0], y: pos[1], tam: num(/\\fs(\d+(?:\.\d+)?)/, Number(e?.[2]) || 96), fonte: /\\fn([^\\}]+)/.exec(crua)?.[1] ?? e?.[1] ?? 'Inter',
    an: num(/\\an(\d)/, Number(e?.[18]) || 5), linhas: m[4].replace(/\{[^}]*\}/g, '').replace(/\\h/g, ' ').split(/\\[Nn]/),
  }
}
