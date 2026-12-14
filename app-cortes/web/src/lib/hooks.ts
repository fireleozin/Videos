import { useCallback, useEffect, useRef, useState } from 'react'
import { ErroApi } from '../api/client'

/** Busca dados e repete a cada `intervalo` ms (0 = não repete). `intervalo` pode mudar conforme os dados. */
export function useDados<T>(
  buscar: () => Promise<T>,
  deps: unknown[] = [],
  intervalo: number | ((d: T | undefined) => number) = 0,
) {
  const [dados, setDados] = useState<T | undefined>(undefined)
  const [erro, setErro] = useState<string | null>(null)
  /** código HTTP do último erro (0 = sem conexão com o app; 404 = não existe mais) */
  const [erroCodigo, setErroCodigo] = useState<number | null>(null)
  const [carregando, setCarregando] = useState(true)
  const ref = useRef(buscar)
  ref.current = buscar
  const intRef = useRef(intervalo)
  intRef.current = intervalo
  const dadosRef = useRef<T | undefined>(undefined)
  const timer = useRef<ReturnType<typeof setTimeout>>()
  const geracao = useRef(0)

  const ciclo = useCallback(async (g: number) => {
    clearTimeout(timer.current)
    try {
      const d = await ref.current()
      if (g !== geracao.current) return
      dadosRef.current = d
      setDados(d)
      setErro(null)
      setErroCodigo(null)
    } catch (e) {
      if (g !== geracao.current) return
      setErro(e instanceof ErroApi ? e.message : String(e))
      setErroCodigo(e instanceof ErroApi ? e.status : 0)
    }
    if (g !== geracao.current) return
    setCarregando(false)
    const i = typeof intRef.current === 'function' ? intRef.current(dadosRef.current) : intRef.current
    clearTimeout(timer.current)
    if (i > 0) timer.current = setTimeout(() => ciclo(g), i)
  }, [])

  /** Busca agora e recomeça a contagem do intervalo. */
  const recarregar = useCallback(() => ciclo(geracao.current), [ciclo])

  useEffect(() => {
    const g = ++geracao.current
    setCarregando(true)
    ciclo(g)
    return () => {
      geracao.current++
      clearTimeout(timer.current)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)

  return { dados, setDados, erro, erroCodigo, carregando, recarregar }
}

export function useAtalho(tecla: string, acao: () => void) {
  const ref = useRef(acao)
  ref.current = acao
  useEffect(() => {
    const f = (e: KeyboardEvent) => {
      const alvo = e.target as HTMLElement
      if (alvo && (alvo.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(alvo.tagName))) return
      if (e.ctrlKey || e.metaKey || e.altKey) return
      if (e.key.toLowerCase() === tecla.toLowerCase()) {
        e.preventDefault()
        ref.current()
      }
    }
    window.addEventListener('keydown', f)
    return () => window.removeEventListener('keydown', f)
  }, [tecla])
}

/** Fecha ao clicar fora / Esc. */
export function useFora<T extends HTMLElement>(aberto: boolean, fechar: () => void) {
  const ref = useRef<T>(null)
  useEffect(() => {
    if (!aberto) return
    const clique = (e: MouseEvent) => ref.current && !ref.current.contains(e.target as Node) && fechar()
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && fechar()
    document.addEventListener('mousedown', clique)
    document.addEventListener('keydown', esc)
    return () => {
      document.removeEventListener('mousedown', clique)
      document.removeEventListener('keydown', esc)
    }
  }, [aberto, fechar])
  return ref
}
