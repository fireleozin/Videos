// Música (1.5.0): busca e download do áudio do YouTube, músicas livres, BPM e "Baixar o áudio (MP3)".
// Contrato em docs/API.md (seção Música). No modo de demonstração (?mock=1) responde com dados de exemplo.
import { MOCK, pedir } from './client'

export type OrigemFaixa = 'youtube' | 'livre'
export type EstadoFaixa = 'pronto' | 'baixando' | 'analisando' | 'erro'

export interface Faixa {
  id: string
  origem: OrigemFaixa
  titulo: string
  autor: string
  url_origem: string
  duracao: number | null
  /** para ouvir no app (null enquanto baixa ou se o arquivo sumiu) */
  arquivo_url: string | null
  nome_arquivo: string | null
  tamanho: number
  /** batidas por minuto (null = ainda analisando ou sem batida clara) */
  bpm: number | null
  /** 0-1: abaixo de 0,3 a batida não é clara (o "Cortar no ritmo" não mexe em nada) */
  confianca: number | null
  estado: EstadoFaixa
  progresso: number | null
  erro: string
  criado: number
  /** true = baixada do YouTube (risco de strike/direitos autorais) */
  risco: boolean
  miniatura_url: string | null
}

export interface FonteLivre { id: string; nome: string; url: string; descricao: string; passos: string[] }

export interface BibliotecaMusica {
  faixas: Faixa[]
  /** o aviso de risco já foi lido ("Entendi") neste canal */
  aviso_aceito: boolean
  canal: string
  baixando: number
  fontes_livres: FonteLivre[]
  pastas: { livres: string; youtube: string; audios: string }
  config: { musica_cortes: boolean; musica_edicao: boolean; musica_arquivo: string; musica_pasta: string; musica_lu_abaixo_voz: number }
}

export interface ResultadoBusca {
  video_id: string
  titulo: string
  autor: string
  duracao: number | null
  url: string
  miniatura_url: string | null
  baixada: boolean
  /** passa de 20 min (mix ou live): não dá para baixar */
  longa: boolean
  ao_vivo: boolean
}

export interface AudioExtraido { nome: string; caminho: string; tamanho: number; url: string }

function chamar<T>(metodo: string, caminho: string, corpo?: unknown): Promise<T> {
  if (MOCK) return import('./musicaMock').then((m) => m.responderMockMusica(metodo, caminho, corpo) as Promise<T>)
  return pedir<T>(metodo, caminho, corpo)
}

const c = (canal?: string) => (canal ? `?canal=${encodeURIComponent(canal)}` : '')

export const apiMusica = {
  biblioteca: (canal?: string) => chamar<BibliotecaMusica>('GET', `/api/musica${c(canal)}`),
  aceitarAviso: (canal: string) => chamar<{ ok: boolean }>('POST', '/api/musica/aviso', { canal }),
  buscar: (q: string) => chamar<{ resultados: ResultadoBusca[] }>('GET', `/api/musica/buscar?q=${encodeURIComponent(q)}`),
  /** baixa ~20 s do meio do começo da música (leva uns segundos) e devolve a URL para tocar */
  previa: (r: Pick<ResultadoBusca, 'video_id' | 'duracao'>) =>
    chamar<{ url: string; segundos: number }>('POST', '/api/musica/previa', { video_id: r.video_id, duracao: r.duracao }),
  baixar: (r: Pick<ResultadoBusca, 'video_id' | 'titulo' | 'autor' | 'duracao'>, canal: string) =>
    chamar<{ id: string }>('POST', '/api/musica/baixar', { ...r, canal }),
  apagar: (id: string) => chamar<{ ok: boolean }>('DELETE', `/api/musica/${encodeURIComponent(id)}`),
  abrirPasta: (qual: 'livres' | 'youtube' | 'audios') => chamar<{ ok: boolean; caminho: string }>('POST', '/api/musica/abrir_pasta', { qual }),
  /** 1.7.8: abre o Explorador com o arquivo da música selecionado */
  mostrarNaPasta: (id: string) => chamar<{ ok: boolean; caminho: string }>('POST', '/api/musica/abrir_pasta', { id }),
  /** MP3 de um corte pronto (item_id) ou de um vídeo original do lote (video) */
  extrairAudio: (d: { lote: string; item_id?: string; video?: string }) => chamar<AudioExtraido>('POST', '/api/musica/extrair_audio', d),
}

// ------------------------------------------------------------------ lista compartilhada (revisão)
// Vários cartões de corte pedem a lista ao mesmo tempo: um pedido só a cada 5 s.
let cache: { quando: number; canal: string; promessa: Promise<BibliotecaMusica> } | null = null
export function bibliotecaCompartilhada(canal?: string): Promise<BibliotecaMusica> {
  const agora = Date.now()
  if (cache && cache.canal === (canal ?? '') && agora - cache.quando < 5000) return cache.promessa
  const promessa = apiMusica.biblioteca(canal)
  cache = { quando: agora, canal: canal ?? '', promessa }
  promessa.catch(() => { cache = null })
  return promessa
}
export function esquecerBiblioteca() { cache = null }

// ------------------------------------------------------------------ formatos
export function rotuloBpm(f: Pick<Faixa, 'bpm' | 'confianca' | 'estado'>): string {
  if (f.estado === 'analisando' || f.estado === 'baixando') return 'medindo a batida…'
  if (!f.bpm || (f.confianca ?? 0) < 0.3) return 'sem batida clara'
  return `ritmo ${Math.round(f.bpm)} batidas/min`
}
export function mmssMusica(s: number | null | undefined): string {
  if (!s || s <= 0) return '—'
  const t = Math.round(s)
  const h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60), seg = String(t % 60).padStart(2, '0')
  return h ? `${h}:${String(m).padStart(2, '0')}:${seg}` : `${m}:${seg}`
}
