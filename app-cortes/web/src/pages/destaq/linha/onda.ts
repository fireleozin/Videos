// A onda da narração gravada. O app não tem a onda pronta deste arquivo: o navegador abre o som uma vez, em 8 kHz e fora da
// tela, e guarda só o tamanho de cada pedacinho. Gravação comprida ou que não abriu fica sem onda (barra lisa).
import { useEffect, useState } from 'react'

const TAXA = 8000
/** tamanhos por segundo: de perto (240 px por segundo) dá um risco a cada 5 px */
export const POR_SEGUNDO = 50
const MAIOR = 15 * 60
export interface Onda { /** duração do arquivo, em segundos */ dur: number; /** 0 a 255; null = sem onda */ picos: Uint8Array | null }

const guardadas = new Map<string, Promise<Onda | null>>()
let fila: Promise<unknown> = Promise.resolve()

/** Só o cabeçalho: diz se é comprida demais antes de baixar tudo. */
const duracaoDe = (url: string) => new Promise<number>((ok, falhou) => {
  const a = new Audio(), fim = (f: () => void) => { clearTimeout(t); a.onloadedmetadata = a.onerror = null; a.removeAttribute('src'); a.load(); f() }
  const t = setTimeout(() => fim(() => falhou(new Error('demorou'))), 20000)
  a.onloadedmetadata = () => { const d = a.duration; fim(() => ok(d)) }
  a.onerror = () => fim(() => falhou(new Error('não abriu')))
  a.preload = 'metadata'
  a.src = url
})
/** Um tamanho por 1/50 s. Para a cada 8 ms de conta, para a tela não engasgar. */
async function medir(canais: Float32Array[]): Promise<Uint8Array> {
  const passo = TAXA / POR_SEGUNDO, n = Math.ceil(canais[0].length / passo), v = new Float32Array(n)
  let maior = 0.02, desde = performance.now()
  for (let k = 0; k < n; k++) {
    let m = 0
    for (const c of canais) for (let i = k * passo, f = Math.min(c.length, i + passo); i < f; i++) { const x = c[i] < 0 ? -c[i] : c[i]; if (x > m) m = x }
    v[k] = m
    if (m > maior) maior = m
    if (k % 64 === 63 && performance.now() - desde > 8) { await new Promise((r) => setTimeout(r)); desde = performance.now() }
  }
  return Uint8Array.from(v, (x) => Math.round((x / maior) * 255))
}
async function abrir(url: string): Promise<Onda> {
  let dur = await duracaoDe(url)
  if (dur > MAIOR) return { dur, picos: null }
  try {
    const r = await fetch(url)
    if (!r.ok) throw new Error(String(r.status))
    const som = await new OfflineAudioContext(1, 1, TAXA).decodeAudioData(await r.arrayBuffer())
    if (!Number.isFinite(dur)) dur = som.duration
    return { dur, picos: await medir(Array.from({ length: Math.min(2, som.numberOfChannels) }, (_, k) => som.getChannelData(k))) }
  } catch { return { dur, picos: null } }
}
function ondaDe(url: string): Promise<Onda | null> {
  let p = guardadas.get(url)
  if (!p) {
    // uma de cada vez: abrir várias juntas pesaria na memória
    p = fila.then(() => abrir(url)).catch(() => { guardadas.delete(url); return null })
    fila = p
    guardadas.set(url, p)
  }
  return p
}
/** url → onda. `vez` muda quando vale tentar de novo a que não abriu (o app acabou de ouvir a gravação). */
export function useOndas(urls: string[], vez: string): Map<string, Onda> {
  const [ondas, setOndas] = useState<Map<string, Onda>>(() => new Map())
  const lista = [...new Set(urls)].sort().join('\n')
  useEffect(() => {
    let vivo = true
    for (const u of lista ? lista.split('\n') : []) void ondaDe(u).then((x) => { if (x && vivo) setOndas((m) => (m.get(u) === x ? m : new Map(m).set(u, x))) })
    return () => { vivo = false }
  }, [lista, vez])
  return ondas
}
