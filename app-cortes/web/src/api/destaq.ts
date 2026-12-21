// Pedidos do Destaq Cut ao app (seção 9 do contrato). No modo de exemplo quem responde é o destaqMock, que guarda o projeto
// na memória.
import { ErroApi, MOCK, MSG_SEM_CONEXAO, pedirAoApp } from './client'
import type {
  AbrirProjeto, ArquivoEscolhido, BuscaAcervo, EstadoProjeto, EstimativaIA, Fala, NovoProjeto, Op, OrigemMidia, PedidoIA, QuemFez, ResumoProjeto, RespostaOps, RespostaPedido, TipoMidia,
} from './tiposDestaq'

const chamar = <T,>(m: string, c: string, corpo?: unknown): Promise<T> =>
  MOCK ? import('./destaqMock').then((x) => x.responderDestaq(m, c, corpo) as Promise<T>) : pedirAoApp<T>(m, c, corpo)

const p = (id: string) => `/api/destaq/${encodeURIComponent(id)}`
const e = encodeURIComponent

export interface CorpoOps { uid: string; rev_base: number; por: QuemFez; grupo: string | null; ops: Op[] }
export interface CorpoChat { uid: string; frase: string; agulha: { video: string; s: number } | null; selecionado: string | null }

export const apiDestaq = {
  listar: () => chamar<{ projetos: ResumoProjeto[] }>('GET', '/api/destaq'),
  criar: (n: NovoProjeto) => chamar<{ id: string }>('POST', '/api/destaq', n),
  abrir: (id: string) => chamar<AbrirProjeto>('GET', p(id)),
  estado: (id: string, rev: number) => chamar<EstadoProjeto>('GET', `${p(id)}/estado?rev=${rev}`),
  ops: (id: string, corpo: CorpoOps) => chamar<RespostaOps>('POST', `${p(id)}/ops`, corpo),
  desfazer: (id: string, n: number | null = null) => chamar<RespostaOps>('POST', `${p(id)}/desfazer`, { n }),
  refazer: (id: string, n: number | null = null) => chamar<RespostaOps>('POST', `${p(id)}/refazer`, { n }),
  chat: (id: string, corpo: CorpoChat) => chamar<RespostaPedido>('POST', `${p(id)}/chat`, corpo),
  /** responde um cartão: "o1", "todas", "aplicar" ou "nao"; `texto` completa o que faltava */
  responder: (id: string, pendencia: string, opcao: string, texto = '') =>
    chamar<RespostaPedido>('POST', `${p(id)}/chat/${e(pendencia)}`, { opcao, texto }),
  sugerir: (id: string) => chamar<RespostaOps>('POST', `${p(id)}/sugerir`),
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
  acervo: (q: string, midia?: TipoMidia | '') => chamar<BuscaAcervo>('GET', `/api/destaq/acervo?q=${e(q)}&midia=${midia ?? ''}`),
  urlAcervo: (origem: OrigemMidia, ref: string) => `/api/destaq/acervo/${e(origem)}/${e(ref)}/arquivo`,
  iaEstimar: (id: string, frase: string) => chamar<EstimativaIA>('POST', `${p(id)}/ia/estimar`, { frase }),
  iaPedir: (id: string, corpo: CorpoChat) => chamar<{ pedido: string }>('POST', `${p(id)}/ia`, corpo),
  iaVer: (pedido: string) => chamar<PedidoIA>('GET', `/api/destaq/ia/${e(pedido)}`),
  iaCancelar: (pedido: string) => chamar<unknown>('DELETE', `/api/destaq/ia/${e(pedido)}`),
  religar: (id: string, video: string, caminho: string) => chamar<{ ok: boolean }>('POST', `${p(id)}/religar`, { video, caminho }),
  /** abre a janela do Windows; `um` = só um arquivo (procurar o vídeo que mudou de lugar). 404 = app sem essa janela */
  escolherVideos: (um = false) => chamar<{ arquivos: ArquivoEscolhido[] }>('POST', '/api/escolher_videos', { um }),
  prepararDeNovo: (id: string, video: string) => chamar<{ ok: boolean }>('POST', `${p(id)}/preparar`, { video }),
  apagar: (id: string) => chamar<{ ok: boolean }>('DELETE', p(id)),
  restaurar: (id: string) => chamar<{ ok: boolean }>('POST', `${p(id)}/restaurar`),
}
