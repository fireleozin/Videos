// Os pedidos à IA que ainda não voltaram. Ficam guardados no navegador, fora do cartão que pediu: sair do projeto, trocar de
// aba ou recarregar não perde a resposta de um pedido pago. Quem pergunta ao app é o Chat, que está sempre montado.
import { useCallback, useEffect, useSyncExternalStore } from 'react'
import { ErroApi } from '../../../api/client'
import { apiDestaq } from '../../../api/destaq'
import type { CorpoChat } from '../../../api/destaq'
import type { PedidoIA } from '../../../api/tiposDestaq'
import type { ControleProjeto } from '../../../lib/destaq/controle'
import { gravarGuardado, lerGuardado } from '../../../lib/guardado'

/** `pedido`: o número que o app deu. Enquanto ele não respondeu ao "Pedir", é `uid:` e o uid: com ele o app reconhece a
 *  repetição, e mandar de novo não cobra duas vezes. */
export interface EsperaIA { pedido: string; uid?: string; frase: string; agulha: CorpoChat['agulha']; selecionado: string | null }
export type FimIA = { f: 'fim'; texto: string; leu?: boolean } | { f: 'erro'; texto: string }
type Mexidas = { controle: ControleProjeto; gestos?: number }

const VAZIA: EsperaIA[] = []
const chave = (id: string) => `destaq-ia:${id}`
export const semNumero = (uid: string) => `uid:${uid}`
const aCaminho = (x: EsperaIA) => !!x.uid && x.pedido === semNumero(x.uid)
const listas = new Map<string, EsperaIA[]>()
const fins = new Map<string, FimIA>()
/** pedidos cujo cartão está na tela: ele mesmo mostra a espera */
const comCartao = new Set<string>()
/** uids que estão saindo agora: não vão duas vezes ao mesmo tempo */
const saindo = new Set<string>()
const ouvintes = new Set<() => void>()
const avisar = () => ouvintes.forEach((f) => f())
const assinar = (f: () => void) => { ouvintes.add(f); return () => { ouvintes.delete(f) } }
function doNavegador(id: string): EsperaIA[] {
  const l = lerGuardado<EsperaIA[]>(chave(id), VAZIA)
  return Array.isArray(l) ? l.filter((x) => typeof x?.pedido === 'string' && typeof x.frase === 'string') : VAZIA
}
function ler(id: string): EsperaIA[] {
  if (!listas.has(id)) listas.set(id, doNavegador(id))
  return listas.get(id)!
}
/** A mesma mudança na lista desta tela e na do navegador: outra janela do mesmo projeto pode ter posto um pedido lá. */
function mudar(id: string, f: (l: EsperaIA[]) => EsperaIA[]) {
  const la = f(doNavegador(id))
  listas.set(id, f(ler(id)))
  gravarGuardado(chave(id), la.length ? la : undefined)
  avisar()
}
const tirar = (id: string, pedido: string) => mudar(id, (l) => l.filter((x) => x.pedido !== pedido))
/** quantas vezes a pessoa tinha mexido no vídeo quando pediu; só vale no editor em que ela pediu */
const mexidas = new Map<string, Mexidas>()

/** Não disse que não: o app fechou, está ocupado ou tropeçou. O pedido pode ter entrado (e ter sido cobrado). */
export const naoSeSabe = (e: unknown) => !(e instanceof ErroApi) || e.status === 0 || e.status >= 500 || [408, 425, 429].includes(e.status)
/** Manda o pedido pago. Ele fica guardado ANTES de sair: se a resposta se perder, ou a página recarregar no meio, vai de novo
 *  com o mesmo uid. Devolve o número dele; null = a pessoa cancelou enquanto ia. */
export async function mandarPedido(id: string, x: Omit<EsperaIA, 'pedido'> & { uid: string }, naTela: boolean, m: Mexidas): Promise<string | null> {
  const eu: EsperaIA = { ...x, pedido: semNumero(x.uid) }
  fins.delete(eu.pedido)
  mexidas.set(eu.pedido, m)
  if (naTela) comCartao.add(eu.pedido)
  mudar(id, (l) => [...l.filter((y) => y.pedido !== eu.pedido), eu])
  return enviar(id, eu)
}
async function enviar(id: string, x: EsperaIA): Promise<string | null> {
  const uid = x.uid!
  saindo.add(uid)
  try {
    const { pedido } = await apiDestaq.iaPedir(id, { uid, frase: x.frase, agulha: x.agulha, selecionado: x.selecionado })
    if (!ler(id).some((y) => y.pedido === x.pedido)) { void apiDestaq.iaCancelar(pedido).catch(() => {}); return null }
    const m = mexidas.get(x.pedido)
    if (m) mexidas.set(pedido, m)
    if (comCartao.has(x.pedido)) comCartao.add(pedido)
    mexidas.delete(x.pedido); tropecos.delete(x.pedido)
    mudar(id, (l) => l.map((y) => (y.pedido === x.pedido ? { ...x, pedido } : y)))
    return pedido
  } catch (e) {
    if (!naoSeSabe(e)) tirar(id, x.pedido)
    throw e
  } finally { saindo.delete(uid) }
}
/** quantas vezes seguidas o app tropeçou ao dizer como vai o pedido: ele continua valendo (já foi pago), e a tela só conta que
 *  está insistindo */
const tropecos = new Map<string, number>()
const tropecar = (pedido: string) => { tropecos.set(pedido, (tropecos.get(pedido) ?? 0) + 1); avisar() }
export const useTropecando = (pedido: string | null) => useSyncExternalStore(assinar, () => (pedido ? tropecos.get(pedido) ?? 0 : 0) >= 3)
function acabar(id: string, pedido: string, fim: FimIA) { tropecos.delete(pedido); mexidas.delete(pedido); fins.set(pedido, fim); tirar(id, pedido) }
export function cancelarEspera(id: string, pedido: string) {
  const eu = ler(id).find((x) => x.pedido === pedido)
  acabar(id, pedido, { f: 'fim', texto: 'Cancelado. Nada mudou no vídeo.' })
  // ainda sem número: se ele estiver indo agora, é cancelado quando o número chegar
  if (!eu || !aCaminho(eu)) void apiDestaq.iaCancelar(pedido).catch(() => {})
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
    /** o fim de verdade: a resposta entra na conversa, e só então ele sai da lista */
    const terminar = (x: EsperaIA, fim: FimIA) => {
      if (fim.f === 'erro' && !comCartao.has(x.pedido)) controle.falar({ tipo: 'nao_da', resumo: fim.texto, botoes: [{ id: 'ia', rotulo: 'Pedir à IA' }] }, null, x)
      acabar(id, x.pedido, fim)
    }
    // Só erro, cancelado, pronto ou "não existe" (404) encerram. App fechado, ocupado, com erro ou com uma resposta que a tela
    // não entende: o pedido pago continua lá, e a tela insiste
    const olhar = async (x: EsperaIA) => {
      if (aCaminho(x)) {
        // com o cartão na tela, quem decide mandar de novo é a pessoa
        if (saindo.has(x.uid!) || comCartao.has(x.pedido)) return
        try { await enviar(id, x) } catch (e) {
          if (naoSeSabe(e)) { if ((e as ErroApi).status !== 0) tropecar(x.pedido) } else terminar(x, { f: 'erro', texto: e instanceof ErroApi && e.status === 428 ? 'Este pedido não chegou à IA. Veja o custo e peça de novo.' : (e as Error).message })
        }
        return
      }
      let r: PedidoIA | null
      try { r = await apiDestaq.iaVer(x.pedido) } catch (e) {
        if (!vivo) return
        if (e instanceof ErroApi && e.status === 404) terminar(x, { f: 'erro', texto: 'O app fechou antes de a IA responder. O pedido pode ter sido cobrado. Se ainda quiser, peça de novo.' })
        else if (!(e instanceof ErroApi && e.status === 0)) tropecar(x.pedido)
        return
      }
      if (!vivo) return
      if (r?.estado !== 'fazendo' && r?.estado !== 'pronto' && r?.estado !== 'erro' && r?.estado !== 'cancelado') { tropecar(x.pedido); return }
      if (tropecos.delete(x.pedido)) avisar()
      if (r.estado === 'fazendo') return
      if (r.estado === 'cancelado') { terminar(x, { f: 'fim', texto: 'Cancelado. Nada mudou no vídeo.' }); return }
      if (r.estado === 'erro' || !r.resposta) { terminar(x, { f: 'erro', texto: r.mensagem || 'A IA não conseguiu responder.' }); return }
      await controle.consultar()
      if (!vivo) return
      const m = mexidas.get(x.pedido)
      try { controle.falar(r.resposta, r.pendencia ?? null, comCartao.has(x.pedido) ? undefined : x, m?.controle === controle ? m.gestos : undefined) } finally {
        terminar(x, { f: 'fim', texto: 'A IA leu. A resposta está logo abaixo.', leu: true })
      }
    }
    const volta = () => { t = setTimeout(async () => { for (const x of lista) if (vivo) await olhar(x); if (vivo) volta() }, 1000) }
    volta()
    return () => { vivo = false; clearTimeout(t) }
  }, [lista, id, controle])
  return soltos ? lista.filter((x) => soltos.split(',').includes(x.pedido)) : VAZIA
}
