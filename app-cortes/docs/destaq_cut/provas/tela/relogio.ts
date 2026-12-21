// Relogio fora do React: quem precisa de 60 quadros por segundo assina e mexe no DOM; o React le devagar.
export interface Relogio { t: number; ir(t: number): void; assinar(f: (t: number) => void): () => void }
export function criarRelogio(): Relogio {
  const ouvintes = new Set<(t: number) => void>()
  const r: Relogio = {
    t: 0,
    ir(t) { r.t = t; for (const f of ouvintes) f(t) },
    assinar(f) { ouvintes.add(f); f(r.t); return () => { ouvintes.delete(f) } },
  }
  return r
}
