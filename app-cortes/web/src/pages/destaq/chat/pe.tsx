// O pé do cartão gruda embaixo da conversa e tapa o que está atrás dele. O botão que fecha o passo de agora (Pedir à IA,
// Pedir, Usar 0:12) mora nele, seja quem for que o desenha; e quem abre algo dentro do cartão rola até aparecer inteiro.
import { createContext, useContext, useEffect } from 'react'
import type { MutableRefObject, ReactNode, RefObject } from 'react'
import { createPortal } from 'react-dom'

export interface PeDoCartao {
  /** onde o botão entra; null = este cartão está sem pé, e o botão fica onde foi escrito */
  lugar: HTMLElement | null
  porLugar: (e: HTMLElement | null) => void
  /** a IA está lendo este pedido: o único botão é o Cancelar dela */
  lendo: boolean
  setLendo: (v: boolean) => void
  /** larga o pedido à IA que este cartão ainda espera */
  soltarIA: MutableRefObject<(() => void) | null>
}
const Ctx = createContext<PeDoCartao | null>(null)
export const ProvedorPe = Ctx.Provider
export const usePe = () => useContext(Ctx)
export function NoPe({ children }: { children: ReactNode }) {
  const pe = usePe()
  return pe?.lugar ? createPortal(children, pe.lugar) : <>{children}</>
}

// A rolagem que o app faz não é a pessoa subindo a conversa: quem acompanhava as respostas continua acompanhando.
const marcas = new WeakMap<HTMLElement, { topo: number; fim: boolean }>()
/** conversas em que o último movimento foi do app, para mostrar um cartão: a próxima resposta também aparece */
const levadas = new WeakSet<HTMLElement>()
/** `fim`: foi até a última resposta */
export function rolarPeloApp(rola: HTMLElement, topo: number, fim = false) {
  rola.scrollTop = topo
  marcas.set(rola, { topo: rola.scrollTop, fim })
  if (fim) levadas.delete(rola); else levadas.add(rola)
}
export const levadaPeloApp = (rola: HTMLElement | null) => !!rola && levadas.has(rola)
/** No aviso de rolagem: foi o app? Assim que a pessoa rola, a marca deixa de valer. */
export function quemRolou(rola: HTMLElement): 'fim' | 'cartao' | 'pessoa' {
  const m = marcas.get(rola)
  if (m && Math.abs(m.topo - rola.scrollTop) < 1) return m.fim ? 'fim' : 'cartao'
  marcas.delete(rola); levadas.delete(rola)
  return 'pessoa'
}

/** Rola a conversa até `ref` ficar inteiro acima do pé (mais alto que o lugar que há: mostra do começo). */
export function useAparecer(ref: RefObject<HTMLElement>, quando: unknown = true) {
  useEffect(() => {
    if (!quando) return
    // depois de a conversa se ajeitar com o tamanho novo do cartão
    const t = setTimeout(() => {
      const el = ref.current, rola = el?.closest<HTMLElement>('[role="log"]')
      if (!el || !rola) return
      const r = el.getBoundingClientRect(), c = rola.getBoundingClientRect()
      const pe = el.closest('[data-cartao]')?.querySelector('[data-largar], [data-decidir]')?.getBoundingClientRect().height ?? 0
      const cabe = c.height - pe - 14
      const d = r.height > cabe || r.top < c.top ? r.top - c.top - 8 : Math.max(0, r.bottom - (c.bottom - pe - 6))
      rolarPeloApp(rola, rola.scrollTop + d)
    }, 60)
    return () => clearTimeout(t)
  }, [quando]) // eslint-disable-line react-hooks/exhaustive-deps
}
