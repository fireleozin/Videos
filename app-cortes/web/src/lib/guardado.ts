// Lembranças da interface neste navegador (dica já vista, novidades lidas…). Sempre com try/catch: em janela
// anônima, com o armazenamento bloqueado ou cheio, a tela funciona igual (só esquece).
import { useCallback, useState } from 'react'

const PREFIXO = 'estudio:'

export function lerGuardado<T>(chave: string, padrao: T): T {
  try {
    const t = localStorage.getItem(PREFIXO + chave)
    return t === null ? padrao : (JSON.parse(t) as T)
  } catch {
    return padrao
  }
}

export function gravarGuardado(chave: string, valor: unknown): void {
  try {
    if (valor === undefined) localStorage.removeItem(PREFIXO + chave)
    else localStorage.setItem(PREFIXO + chave, JSON.stringify(valor))
  } catch {
    /* sem armazenamento: só não lembra */
  }
}

/** Valor lembrado neste navegador, como um useState. */
export function useGuardado<T>(chave: string, padrao: T): [T, (v: T) => void] {
  const [v, setV] = useState<T>(() => lerGuardado(chave, padrao))
  const set = useCallback((n: T) => { setV(n); gravarGuardado(chave, n) }, [chave])
  return [v, set]
}

const SETE_DIAS = 7 * 86400 * 1000

/** Selo "Novo": some no primeiro uso (usar()) ou 7 dias depois de aparecer pela primeira vez. */
export function useNovo(id: string): { mostrar: boolean; usar: () => void } {
  const [estado, setEstado] = useState<{ desde: number; usado?: boolean }>(() => {
    const visto = lerGuardado<{ desde: number; usado?: boolean } | null>(`novo:${id}`, null)
    if (!visto) {
      const novo = { desde: Date.now() }
      gravarGuardado(`novo:${id}`, novo)
      return novo
    }
    return visto
  })
  const mostrar = !estado.usado && Date.now() - estado.desde < SETE_DIAS
  const usar = useCallback(() => {
    setEstado((e) => {
      if (e.usado) return e
      const n = { ...e, usado: true }
      gravarGuardado(`novo:${id}`, n)
      return n
    })
  }, [id])
  return { mostrar, usar }
}
