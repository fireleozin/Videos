// Os pedidos à IA que ainda não voltaram. Ficam guardados no navegador, fora do cartão que pediu: sair do projeto, trocar de
// aba ou recarregar não perde a resposta de um pedido pago. Quem pergunta ao app é o Chat, que está sempre montado.
import { useCallback, useEffect, useSyncExternalStore } from 'react'
import { ErroApi } from '../../../api/client'
import { apiDestaq } from '../../../api/destaq'
import type { CorpoChat } from '../../../api/destaq'
import type { ControleProjeto } from '../../../lib/destaq/controle'
import { gravarGuardado, lerGuardado } from '../../../lib/guardado'

export interface EsperaIA { pedido: string; frase: string; agulha: CorpoChat['agulha']; selecionado: string | null }
export type FimIA = { f: 'fim'; texto: string; leu?: boolean } | { f: 'erro'; texto: string }

const VAZIA: EsperaIA[] = []
const chave = (id: string) => `destaq-ia:${id}`
const listas = new Map<string, EsperaIA[]>()
const fins = new Map<string, FimIA>()
/** pedidos cujo cartão está na tela: ele mesmo mostra a espera */
const comCartao = new Set<string>()
const ouvintes = new Set<() => void>()
const avisar = () => ouvintes.forEach((f) => f())
const assinar = (f: () => void) => { ouvintes.add(f); return () => { ouvintes.delete(f) } }
function ler(id: string): EsperaIA[] {
  if (!listas.has(id)) {
    const l = lerGuardado<EsperaIA[]>(chave(id), VAZIA)
    listas.set(id, Array.isArray(l) ? l.filter((x) => typeof x?.pedido === 'string' && typeof x.frase === 'string') : VAZIA)
  }
  return listas.get(id)!
}
function gravar(id: string, l: EsperaIA[]) { listas.set(id, l); gravarGuardado(chave(id), l.length ? l : undefined); avisar() }
/** quantas vezes a pessoa tinha mexido no vídeo quando pediu; só vale no editor em que ela pediu */
const mexidas = new Map<string, { controle: ControleProjeto; gestos: number }>()
export function esperar(id: string, x: EsperaIA, naTela: boolean, m?: { controle: ControleProjeto; gestos?: number }) { if (m?.gestos !== undefined) mexidas.set(x.pedido, { controle: m.controle, gestos: m.gestos }); if (naTela) comCartao.add(x.pedido); gravar(id, [...ler(id), x]) }
/** quantas vezes seguidas o app tropeçou ao dizer como vai o pedido: ele continua valendo (já foi pago), e a tela só conta que
 *  está insistindo */
const tropecos = new Map<string, number>()
export const useTropecando = (pedido: string | null) => useSyncExternalStore(assinar, () => (pedido ? tropecos.get(pedido) ?? 0 : 0) >= 3)
function acabar(id: string, pedido: string, fim: FimIA) { tropecos.delete(pedido); fins.set(pedido, fim); gravar(id, ler(id).filter((x) => x.pedido !== pedido)) }
export function cancelarEspera(id: string, pedido: string) {
  acabar(id, pedido, { f: 'fim', texto: 'Cancelado. Nada mudou no vídeo.' })
  void apiDestaq.iaCancelar(pedido).catch(() => {})
}
/** Como terminou o pedido deste cartão (null = ainda lendo). Enquanto o cartão está na tela, a conversa não repete a espera. */
export function useFimIA(pedido: string | null): FimIA | null {
  useEffect(() => {
    if (!pedido) return
    comCartao.add(pedido); avisar()
    return () => { comCartao.delete(pedido); avisar() }
  }, [pedido])
  return useSyncExternalStore(assinar, () => (pedido ? fins.get(pedido) ?? null : null))
}

/** Pergunta ao app por todos os pedidos deste projeto e põe cada resposta na conversa. Devolve os que não têm cartão na tela. */
export function useEsperasIA(id: string, controle: ControleProjeto): EsperaIA[] {
  const lista = useSyncExternalStore(assinar, useCallback(() => ler(id), [id]))
  const soltos = useSyncExternalStore(assinar, () => lista.filter((x) => !comCartao.has(x.pedido)).map((x) => x.pedido).join())
  useEffect(() => {
    if (!lista.length) return
    let vivo = true, t: ReturnType<typeof setTimeout>
    const olhar = async (x: EsperaIA) => {
      let fim: FimIA | null = null
      try {
        // só o 404 diz que o pedido não existe mais. App fechado, ocupado ou com erro: a resposta paga continua lá, e a tela insiste
        const r = await apiDestaq.iaVer(x.pedido).catch((e: unknown) => {
          if (e instanceof ErroApi && e.status === 404) throw e
          if (!(e instanceof ErroApi && e.status === 0)) { tropecos.set(x.pedido, (tropecos.get(x.pedido) ?? 0) + 1); avisar() }
          return null
        })
        if (r && tropecos.delete(x.pedido)) avisar()
        if (!vivo || !r || r.estado === 'fazendo') return
        if (r.estado === 'pronto' && r.resposta) {
          await controle.consultar()
          if (!vivo) return
          const m = mexidas.get(x.pedido)
          mexidas.delete(x.pedido)
          controle.falar(r.resposta, r.pendencia ?? null, comCartao.has(x.pedido) ? undefined : x, m?.controle === controle ? m.gestos : undefined)
          fim = { f: 'fim', texto: 'A IA leu. A resposta está logo abaixo.', leu: true }
        } else fim = r.estado === 'cancelado' ? { f: 'fim', texto: 'Cancelado. Nada mudou no vídeo.' } : { f: 'erro', texto: r.mensagem || 'A IA não conseguiu responder.' }
      } catch (e) {
        if (!vivo) return
        fim = { f: 'erro', texto: e instanceof ErroApi && e.status === 404 ? 'O app fechou antes de a IA responder. Peça de novo.' : e instanceof Error ? e.message : String(e) }
      }
      if (fim.f === 'erro' && !comCartao.has(x.pedido)) controle.falar({ tipo: 'nao_da', resumo: fim.texto, botoes: [{ id: 'ia', rotulo: 'Pedir à IA' }] }, null, x)
      acabar(id, x.pedido, fim)
    }
    const volta = () => { t = setTimeout(async () => { for (const x of lista) if (vivo) await olhar(x); if (vivo) volta() }, 1000) }
    volta()
    return () => { vivo = false; clearTimeout(t) }
  }, [lista, id, controle])
  return soltos ? lista.filter((x) => soltos.split(',').includes(x.pedido)) : VAZIA
}
