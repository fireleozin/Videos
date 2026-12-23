import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react'
import { cx } from '../lib/formato'
import { ErroApi } from '../api/client'

type Tipo = 'ok' | 'erro' | 'info'
interface Item { id: number; tipo: Tipo; texto: string; vezes: number }

interface Api {
  ok: (t: string) => void
  erro: (t: unknown) => void
  info: (t: string) => void
}
const Ctx = createContext<Api>({ ok: () => {}, erro: () => {}, info: () => {} })
export const useToast = () => useContext(Ctx)

/** 1.8.1 (pedido da dona): o aviso de erro some em 7 s, mas a mensagem fica no "!" ao lado do sino até a pessoa tirar. */
export interface ErroGuardado { texto: string; quando: number; vezes: number; visto: boolean }
interface ErrosApi { erros: ErroGuardado[]; verTodos: () => void; tirar: (texto?: string) => void }
const CtxErros = createContext<ErrosApi>({ erros: [], verTodos: () => {}, tirar: () => {} })
export const useErrosGuardados = () => useContext(CtxErros)
const MAX_ERROS = 20
const CHAVE_ERROS = 'erros-guardados'      // recarregar a janela não perde; fechar o app limpa

let seq = 0
export function ProvedorToast({ children }: { children: ReactNode }) {
  const [itens, setItens] = useState<Item[]>([])
  const [erros, setErros] = useState<ErroGuardado[]>(() => {
    try { const l = JSON.parse(sessionStorage.getItem(CHAVE_ERROS) ?? '[]'); return Array.isArray(l) ? l.filter((e) => typeof e?.texto === 'string') : [] } catch { return [] }
  })
  useEffect(() => { try { sessionStorage.setItem(CHAVE_ERROS, JSON.stringify(erros)) } catch { /* sem armazenamento */ } }, [erros])
  const relogios = useRef(new Map<number, ReturnType<typeof setTimeout>>())
  const tirar = useCallback((id: number) => {
    clearTimeout(relogios.current.get(id))
    relogios.current.delete(id)
    setItens((l) => l.filter((i) => i.id !== id))
  }, [])
  const agendar = useCallback((id: number, tipo: Tipo) => {
    clearTimeout(relogios.current.get(id))
    relogios.current.set(id, setTimeout(() => tirar(id), tipo === 'erro' ? 7000 : 3200))
  }, [tirar])
  const por = useCallback(
    (tipo: Tipo, texto: string) => {
      if (tipo === 'erro') {
        setErros((l) => [{ texto, quando: Date.now(), vezes: (l.find((e) => e.texto === texto)?.vezes ?? 0) + 1, visto: false },
          ...l.filter((e) => e.texto !== texto)].slice(0, MAX_ERROS))
      }
      setItens((l) => {
        // mesmo texto já aberto: não empilha, só conta "×2" e reinicia o tempo
        const igual = l.find((i) => i.texto === texto && i.tipo === tipo)
        if (igual) {
          agendar(igual.id, tipo)
          return l.map((i) => (i === igual ? { ...i, vezes: i.vezes + 1 } : i))
        }
        const id = ++seq
        agendar(id, tipo)
        return [...l.slice(-3), { id, tipo, texto, vezes: 1 }]
      })
    },
    [agendar],
  )
  const api = useMemo<Api>(
    () => ({
      ok: (t) => por('ok', t),
      info: (t) => por('info', t),
      erro: (e) => por('erro', e instanceof ErroApi || e instanceof Error ? e.message : String(e)),
    }),
    [por],
  )
  useEffect(() => {
    const avisar = () => por('info', 'Abri no seu navegador. Se não apareceu, veja na barra de tarefas.')
    window.addEventListener('abriu-no-navegador', avisar)
    return () => window.removeEventListener('abriu-no-navegador', avisar)
  }, [por])
  const guardados = useMemo<ErrosApi>(() => ({
    erros,
    verTodos: () => { setItens((l) => l.filter((i) => i.tipo !== 'erro')); setErros((l) => (l.some((e) => !e.visto) ? l.map((e) => ({ ...e, visto: true })) : l)) },      // o balão não fica por cima da lista
    tirar: (texto) => setErros((l) => (texto === undefined ? [] : l.filter((e) => e.texto !== texto))),
  }), [erros])
  return (
    <Ctx.Provider value={api}>
      <CtxErros.Provider value={guardados}>{children}</CtxErros.Provider>
      <div className="pointer-events-none fixed right-6 top-[68px] z-[60] flex w-[380px] flex-col gap-2" aria-live="polite">
        {itens.map((i) => {
          const Icone = i.tipo === 'ok' ? CheckCircle2 : i.tipo === 'erro' ? AlertCircle : Info
          return (
            <div key={i.id} className="pointer-events-auto flex animate-entra items-start gap-3 rounded-xl border border-linha2 bg-painel2 px-3.5 py-3 shadow-flutua">
              <Icone className={cx('mt-0.5 h-4 w-4 shrink-0', i.tipo === 'ok' ? 'text-sucesso' : i.tipo === 'erro' ? 'text-erro' : 'text-primario-claro')} />
              <p className="min-w-0 flex-1 text-[13px] leading-5 text-texto">{i.texto}{i.vezes > 1 && <span className="num ml-1.5 text-texto3">×{i.vezes}</span>}</p>
              <button aria-label="Fechar aviso" onClick={() => { tirar(i.id); if (i.tipo === 'erro') guardados.tirar(i.texto) }} className="text-texto3 hover:text-texto"><X className="h-4 w-4" /></button>
            </div>
          )
        })}
      </div>
    </Ctx.Provider>
  )
}
