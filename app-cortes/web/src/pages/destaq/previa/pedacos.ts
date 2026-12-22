// De onde vem a imagem e o som de cada pedaço do vídeo final: a base leve; enquanto ela não chega, as partes prontas ou o
// original; se nada abre, o tempo anda sobre a miniatura.
import type { ParteEnquadro, Preparo, Volume } from '../../../api/tiposDestaq.ts'
import type { PedacoFinal } from '../../../lib/destaq/edl.ts'
import type { PedacoBase } from '../../../lib/playerBase.ts'

/** sem = nada para tocar ainda (miniatura); original = a filmagem crua, com a placa aparecendo */
export type Fonte = 'base' | 'original' | 'sem'
export interface Fonte1 { fonte: Fonte; url: string; desloc: number; som: string; de: number; ate: number; /** nome da parte da base */ parte?: string }

export interface OpcoesFonte {
  /** pode tocar o original enquanto a base não chega */
  original: boolean
  /** endereços que o navegador não abriu; true = abre só o som (HEVC) */
  ruins: ReadonlyMap<string, boolean>
  /** faixas da origem em que esta parte da base mostra um enquadramento que a pessoa já mudou: até a nova chegar, vale o
   *  original com o recorte dela */
  mudou?: (url: string, de: number, ate: number) => [number, number][]
}

type Enquadre = Pick<ParteEnquadro, 'inicio' | 'fim' | 'modo' | 'x_pct' | 'y_pct' | 'escala'>
/** Onde a imagem movida à mão ficou diferente entre `antes` e `agora`. */
export function ondeMudou(antes: Enquadre[], agora: Enquadre[], de: number, ate: number): [number, number][] {
  if (antes === agora) return []
  const pontos = [...new Set([de, ate, ...[...antes, ...agora].flatMap((q) => [q.inicio, q.fim])])].filter((x) => x >= de && x <= ate).sort((a, b) => a - b)
  const jeito = (l: Enquadre[], s: number) => { const q = l.find((x) => s >= x.inicio && s < x.fim); return q && q.modo !== 'auto' ? JSON.stringify([q.modo, q.x_pct, q.y_pct, q.escala]) : '' }
  const out: [number, number][] = []
  for (let k = 0; k + 1 < pontos.length; k++) {
    const a = pontos[k], b = pontos[k + 1], m = (a + Math.min(b, a + 1e6)) / 2
    if (b - a < 0.01 || jeito(antes, m) === jeito(agora, m)) continue
    const u = out[out.length - 1]
    if (u && u[1] === a) u[1] = b; else out.push([a, b])
  }
  return out
}

/** As fontes de um vídeo, em faixas seguidas que cobrem de 0 ao fim. */
export function fontesDoVideo(p: Preparo[string] | undefined, o: OpcoesFonte): Fonte1[] {
  const boa = (u?: string | null): u is string => !!u && !o.ruins.has(u)
  const orig = p?.original?.url
  // a base não tem som. Enquanto o da voz limpa não chega, vale o do original (que pode ser o único que o navegador abre: HEVC)
  const som = boa(p?.som?.url) ? p.som.url : o.original && orig && o.ruins.get(orig) !== false ? orig : ''
  // o pedaço que a pessoa acabou de enquadrar, dentro de uma parte da base feita antes disso
  const trocar = (l: Fonte1[]) => (!o.mudou || !o.original || !boa(orig) ? l : l.flatMap((f): Fonte1[] => {
    const velhas = f.fonte === 'base' ? o.mudou!(f.url, f.de, f.ate) : [], saida: Fonte1[] = []
    let y = f.de
    for (const [a, b] of velhas) { if (a > y) saida.push({ ...f, de: y, ate: a }); saida.push({ fonte: 'original', url: orig, desloc: 0, som, de: a, ate: b }); y = b }
    return velhas.length ? [...saida, ...(f.ate > y ? [{ ...f, de: y }] : [])] : [f]
  }))
  if (boa(p?.base.url)) return trocar([{ fonte: 'base', url: p.base.url, desloc: 0, som, de: 0, ate: Infinity }])
  const resto: Omit<Fonte1, 'de' | 'ate'> = o.original && boa(orig)
    ? { fonte: 'original', url: orig, desloc: 0, som: '' }
    : { fonte: 'sem', url: '', desloc: 0, som }
  const out: Fonte1[] = []
  let x = 0
  const partes = [...(p?.base.partes ?? [])].sort((a, b) => a.de - b.de), ultima = partes[partes.length - 1]
  for (const q of partes.filter((y) => boa(y.url))) {
    if (q.ate - Math.max(q.de, x) < 0.1) continue
    if (q.de - x > 0.02) out.push({ ...resto, de: x, ate: q.de })
    out.push({ fonte: 'base', url: q.url, desloc: q.de, som, de: Math.max(q.de, x), ate: q.ate, parte: String(q.de) })
    x = q.ate
  }
  // a última parte acaba onde o arquivo acaba: a sobra de um quadro não volta para o original, com a placa aparecendo
  if (p?.base.estado === 'ok' && out.length && boa(ultima.url) && x > ultima.ate - 0.1) out[out.length - 1].ate = Infinity
  else out.push({ ...resto, de: x, ate: Infinity })
  return trocar(out)
}

export function pedacosDaPrevia(finais: PedacoFinal[], fontes: Record<string, Fonte1[]>, volumes: Volume[]): PedacoBase[] {
  const ganhos: Record<string, [number, number, number][]> = {}
  for (const v of volumes) (ganhos[v.video] ??= []).push([v.inicio, v.fim, v.ganho_db <= -60 ? 0 : 10 ** (v.ganho_db / 20)])
  const out: PedacoBase[] = []
  for (const p of finais) {
    const comum = { velocidade: p.vel, origem: p.video, ganhos: ganhos[p.video] }
    for (const f of fontes[p.video] ?? [{ fonte: 'sem', url: '', desloc: 0, som: '', de: 0, ate: Infinity } as Fonte1]) {
      if (p.parado) {
        if (p.ini < f.de - 1e-3 || p.ini >= f.ate - 1e-3) continue
        out.push({ ...comum, url: f.url, desloc: f.desloc, som: f.som, inicio: p.ini, fim: p.ini, parado: p.dur * p.vel, montado: p.montado, final: p.em })
        break
      }
      const a = Math.max(p.ini, f.de), b = Math.min(p.fim, f.ate)
      if (b - a <= 0.001) continue
      out.push({ ...comum, url: f.url, desloc: f.desloc, som: f.som, parte: f.parte, inicio: a, fim: b, montado: p.montado + a - p.ini, final: p.em + (a - p.ini) / p.vel })
    }
  }
  return out
}

export const fonteEm = (fs: Fonte1[] | undefined, s: number): Fonte1 | undefined => fs?.find((f) => s >= f.de - 1e-3 && s < f.ate)
