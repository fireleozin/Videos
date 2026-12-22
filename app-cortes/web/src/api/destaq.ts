// Pedidos do Destaq Cut ao app (seção 9 do contrato). No modo de exemplo quem responde é o destaqMock, que guarda o projeto
// na memória.
import { ErroApi, MOCK, api, MSG_SEM_CONEXAO, enviarArquivo, pedirAoApp } from './client'
import type {
  AbrirProjeto, ArquivoEscolhido, BuscaAcervo, CelularAberto, EstadoCelular, EstadoProjeto, EstimativaIA, Fala, NovoProjeto, OpcaoAcervo, Op, OrigemMidia, PedidoIA, PrevisaoGerar, QuemFez, ResumoProjeto, RespostaOps, RespostaPedido, TipoMidia,
} from './tiposDestaq'

import type { Pronto } from './types'

const chamar = <T,>(m: string, c: string, corpo?: unknown): Promise<T> =>
  MOCK ? import('./destaqMock').then((x) => x.responderDestaq(m, c, corpo) as Promise<T>) : pedirAoApp<T>(m, c, corpo)

const p = (id: string) => `/api/destaq/${encodeURIComponent(id)}`
const e = encodeURIComponent

export interface CorpoOps { uid: string; rev_base: number; por: QuemFez; grupo: string | null; ops: Op[] }
export type VideoPronto = Pick<Pronto, 'item_id' | 'url' | 'miniatura_url'>
export interface CorpoChat { uid: string; frase: string; agulha: { video: string; s: number } | null; selecionado: string | null }
export type PerguntaIA = Omit<CorpoChat, 'uid'>
/** 428: a pessoa ainda não viu o custo desta frase. A tela mostra o cartão do custo com `estimativa` e pede de novo. */
export class FaltaVerCusto extends ErroApi {
  constructor(mensagem: string, readonly estimativa: EstimativaIA) { super(428, mensagem) }
}
async function pedirIA(id: string, corpo: CorpoChat): Promise<{ pedido: string }> {
  const rota = `${p(id)}/ia`
  if (MOCK) return chamar('POST', rota, corpo)
  let r: Response
  try { r = await fetch(rota, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) }) } catch { throw new ErroApi(0, MSG_SEM_CONEXAO) }
  const j = await r.json().catch(() => null)
  if (r.ok) return j
  const d = j?.detail, e = [j?.estimativa, d?.estimativa, d, j].find((x) => typeof x?.usd === 'number') as EstimativaIA | undefined
  const frase = [d, d?.mensagem, j?.mensagem].find((x) => typeof x === 'string') as string | undefined
  if (r.status === 428 && e) throw new FaltaVerCusto(frase ?? 'Veja o custo antes de pedir à IA.', e)
  throw new ErroApi(r.status, frase ?? 'A IA não respondeu. Tente de novo.')
}

export const apiDestaq = {
  listar: () => chamar<{ projetos: ResumoProjeto[] }>('GET', '/api/destaq'),
  criar: (n: NovoProjeto) => chamar<{ id: string }>('POST', '/api/destaq', n),
  abrir: (id: string) => chamar<AbrirProjeto>('GET', p(id)),
  estado: (id: string, rev: number) => chamar<EstadoProjeto>('GET', `${p(id)}/estado?rev=${rev}`),
  ops: (id: string, corpo: CorpoOps) => chamar<RespostaOps>('POST', `${p(id)}/ops`, corpo),
  // o `uid` marca o pedido: se a resposta se perdeu e ele vai de novo, o app devolve o que já fez, sem fazer outra vez
  desfazer: (id: string, n: number | null = null, uid?: string) => chamar<RespostaOps>('POST', `${p(id)}/desfazer`, { n, uid }),
  refazer: (id: string, n: number | null = null, uid?: string) => chamar<RespostaOps>('POST', `${p(id)}/refazer`, { n, uid }),
  chat: (id: string, corpo: CorpoChat) => chamar<RespostaPedido>('POST', `${p(id)}/chat`, corpo),
  /** responde um cartão: "o1", "todas", "aplicar", "nao" ou "aqui:<vídeo>:<segundo>"; `texto` completa o que faltava */
  responder: (id: string, pendencia: string, opcao: string, texto = '', uid?: string) =>
    chamar<RespostaPedido>('POST', `${p(id)}/chat/${e(pendencia)}`, { opcao, texto, uid }),
  sugerir: (id: string, uid?: string) => chamar<RespostaOps>('POST', `${p(id)}/sugerir`, { uid }),
  fala: (id: string) => chamar<Fala>('GET', `${p(id)}/fala`),
  legenda: async (id: string, rev: number): Promise<string> => {
    const rota = `${p(id)}/legenda.ass?rev=${rev}`
    if (MOCK) return (await import('./destaqMock')).responderDestaq('GET', rota) as Promise<string>
    let r: Response
    try { r = await fetch(rota) } catch { throw new ErroApi(0, MSG_SEM_CONEXAO) }
    if (!r.ok) throw new ErroApi(r.status, 'Não consegui preparar a legenda da prévia.')
    return r.text()
  },
  janela: (id: string, em: number, dur = 10) => chamar<{ geracao: number }>('POST', `${p(id)}/janela`, { em, dur }),
  cancelarJanela: (id: string) => chamar<unknown>('DELETE', `${p(id)}/janela`),
  gerar: (id: string, a_noite = false, qualidade: string | null = null) => chamar<{ ok: boolean }>('POST', `${p(id)}/gerar`, { qualidade, a_noite }),
  /** quanto leva e o que vai ficar de fora, antes de gerar */
  previsaoDeGerar: (id: string) => chamar<PrevisaoGerar>('GET', `${p(id)}/gerar`),
  /** "sempre": a regra deixa de valer nos projetos novos deste canal (neste projeto, use regra.apagar) */
  tirarSempre: (chave: string, canal: string) => chamar<unknown>('DELETE', `/api/destaq/regras/${e(chave)}?canal=${e(canal)}`),
  /** para a geração em andamento ou tira da fila */
  pararDeGerar: (id: string) => chamar<{ ok: boolean }>('DELETE', `${p(id)}/gerar`),
  /** o vídeo que já foi gerado, para assistir sem sair do editor */
  pronto: async (id: string): Promise<VideoPronto | null> => {
    if (MOCK) return chamar<VideoPronto | null>('GET', `${p(id)}/pronto`)
    const x = (await api.lote(id)).prontos
    return x.find((y) => y.item_id === 'E1') ?? x[0] ?? null
  },
  acervo: (q: string, midia?: TipoMidia | '') => chamar<BuscaAcervo>('GET', `/api/destaq/acervo?q=${e(q)}&midia=${midia ?? ''}`),
  urlAcervo: (origem: OrigemMidia, ref: string) => `/api/destaq/acervo/${e(origem)}/${e(ref)}/arquivo`,
  iaEstimar: (id: string, corpo: PerguntaIA) => chamar<EstimativaIA>('POST', `${p(id)}/ia/estimar`, corpo),
  /** lança FaltaVerCusto quando o custo desta frase ainda não foi mostrado */
  iaPedir: pedirIA,
  iaVer: (pedido: string) => chamar<PedidoIA>('GET', `/api/destaq/ia/${e(pedido)}`),
  iaCancelar: (pedido: string) => chamar<unknown>('DELETE', `/api/destaq/ia/${e(pedido)}`),
  religar: (id: string, video: string, caminho: string) => chamar<{ ok: boolean }>('POST', `${p(id)}/religar`, { video, caminho }),
  /** abre a janela do Windows; `um` = só um arquivo (procurar o vídeo que mudou de lugar); "midia" = também imagem e som.
   *  404 = app sem essa janela */
  escolherVideos: (um = false, tipo: 'video' | 'midia' = 'video') => chamar<{ arquivos: ArquivoEscolhido[] }>('POST', '/api/escolher_videos', { um, tipo }),
  /** mais vídeos no projeto, no fim ou antes de um pedaço */
  acrescentarVideos: (id: string, corpo: { arquivos: string[]; links: string[]; antes_de?: string | null }) => chamar<RespostaOps>('POST', `${p(id)}/videos`, { antes_de: null, ...corpo }),
  /** imagem, som ou vídeo da pessoa: o app copia para o projeto e devolve pronto para `midia.inserir` (origem "arquivo") */
  arquivo: (id: string, corpo: { caminho: string }) => chamar<OpcaoAcervo>('POST', `${p(id)}/arquivo`, corpo),
  /** o que a pessoa falou no microfone do chat, em texto */
  ditado: (som: Blob): Promise<{ texto: string; aviso: string | null }> => {
    if (MOCK) return chamar('POST', '/api/destaq/ditado')
    const tipo = /ogg/.test(som.type) ? 'ogg' : /mp4/.test(som.type) ? 'm4a' : 'webm'
    return enviarArquivo('/api/destaq/ditado', new File([som], `pedido.${tipo}`, { type: som.type || 'audio/webm' })).promessa as Promise<{ texto: string; aviso: string | null }>
  },
  /** receber vídeos do celular pelo QR; fechar não apaga o que já chegou inteiro */
  celular: {
    abrir: () => chamar<CelularAberto>('POST', '/api/destaq/celular'),
    ver: (id: string) => chamar<EstadoCelular>('GET', `/api/destaq/celular/${e(id)}`),
    fechar: (id: string) => chamar<unknown>('DELETE', `/api/destaq/celular/${e(id)}`),
  },
  prepararDeNovo: (id: string, video: string) => chamar<{ ok: boolean }>('POST', `${p(id)}/preparar`, { video }),
  apagar: (id: string) => chamar<{ ok: boolean }>('DELETE', p(id)),
  restaurar: (id: string) => chamar<{ ok: boolean }>('POST', `${p(id)}/restaurar`),
}
