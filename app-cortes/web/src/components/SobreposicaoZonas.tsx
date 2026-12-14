// Áreas que cada rede cobre com os próprios botões e textos (vídeo 9:16 em 1080×1920). Medidas aproximadas,
// conferidas em telas de celular comuns; servem para avisar, não para travar nada.
export type Plataforma = 'tiktok' | 'reels' | 'shorts'
export interface Retangulo { x0: number; y0: number; x1: number; y1: number }
export interface ZonaRede extends Retangulo { nome: string }

const W = 1080
const H = 1920

export const ZONAS: Record<Plataforma, { nome: string; zonas: ZonaRede[] }> = {
  tiktok: {
    nome: 'TikTok',
    zonas: [
      { nome: 'as abas do topo', x0: 0, y0: 0, x1: W, y1: 210 },
      { nome: 'o nome e a legenda do post', x0: 0, y0: 1440, x1: W, y1: H },
      { nome: 'os botões da direita', x0: 900, y0: 800, x1: W, y1: 1700 },
    ],
  },
  reels: {
    nome: 'Reels',
    zonas: [
      { nome: 'a faixa do topo', x0: 0, y0: 0, x1: W, y1: 200 },
      { nome: 'o nome e a legenda do post', x0: 0, y0: 1500, x1: W, y1: H },
      { nome: 'os botões da direita', x0: 920, y0: 780, x1: W, y1: 1700 },
    ],
  },
  shorts: {
    nome: 'Shorts',
    zonas: [
      { nome: 'a faixa do topo', x0: 0, y0: 0, x1: W, y1: 150 },
      { nome: 'o nome e a legenda do post', x0: 0, y0: 1550, x1: W, y1: H },
      { nome: 'os botões da direita', x0: 900, y0: 760, x1: W, y1: 1700 },
    ],
  },
}

export interface ElementoTela extends Retangulo {
  /** "o gancho", "a legenda"… (entra na frase do aviso) */
  nome: string
}

const cruza = (a: Retangulo, b: Retangulo) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1

/** Frases de aviso: "A legenda cai sob os botões da direita do TikTok." (uma por elemento). */
export function conflitosZonas(p: Plataforma, elementos: (ElementoTela & { como?: string })[]): string[] {
  const { nome, zonas } = ZONAS[p]
  const out: string[] = []
  for (const e of elementos) {
    const z = zonas.filter((x) => cruza(e, x))
    if (z.length) out.push(`${e.nome[0].toUpperCase()}${e.nome.slice(1)} cai sob ${z.map((x) => x.nome).join(' e ')} do ${nome}${e.como ? `: ${e.como}` : ''}.`)
  }
  return out
}

/** Camada da prévia com as áreas cobertas hachuradas. Vai dentro da tela do celular (position: relative). */
export function SobreposicaoZonas({ plataforma }: { plataforma: Plataforma }) {
  const { nome, zonas } = ZONAS[plataforma]
  return (
    <div className="pointer-events-none absolute inset-0 z-10" aria-label={`Áreas cobertas pelo ${nome}`} role="img">
      {zonas.map((z) => (
        <div key={z.nome} className="hachura absolute" title={z.nome}
          style={{ left: `${(z.x0 / W) * 100}%`, top: `${(z.y0 / H) * 100}%`, width: `${((z.x1 - z.x0) / W) * 100}%`, height: `${((z.y1 - z.y0) / H) * 100}%` }} />
      ))}
    </div>
  )
}
