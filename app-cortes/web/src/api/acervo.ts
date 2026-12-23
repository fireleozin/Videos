// Aba Biblioteca (1.8.0): tudo que foi baixado ou criado e está no PC. A tela só manda a chave do item.
import { MOCK, pedir } from './client'

export type TipoAcervo = 'video' | 'audio' | 'meme' | 'efeito' | 'voz'
export interface ItemAcervo {
  id: string
  tipo: TipoAcervo
  nome: string
  origem: string
  tamanho: number
  criado: number | null
  duracao: number | null
  /** como abrir aqui (null = só na pasta) */
  ver: 'audio' | 'video' | 'imagem' | null
  url: string | null
  miniatura_url: string | null
  /** livre = lote já gerado: apagar só impede gerar de novo */
  usado_em: { id: string; nome: string; livre: boolean }[]
  /** dias até a limpeza automática levar (null = não some sozinho) */
  some_em_dias: number | null
  /** null = "Guardar" não se aplica */
  guardado: boolean | null
  /** tirar = o arquivo está na pasta da pessoa: só sai da lista */
  acao: 'apagar' | 'tirar'
  /** download com vários arquivos */
  n?: number
  /** é a música padrão dos vídeos (Configurações) */
  padrao?: boolean
  /** a voz também está na ElevenLabs */
  nuvem?: boolean
}
export interface Acervo { itens: ItemAcervo[]; falhas: string[]; limpeza_dias: number | null }
export interface Ocupacao { total: number; partes: { nome: string; tamanho: number; para: string | null }[] }

const MB = 1024 ** 2, DIA = 86400, AGORA = Date.now() / 1000
const it = (id: string, tipo: TipoAcervo, nome: string, origem: string, mb: number, dias: number, x: Partial<ItemAcervo> = {}): ItemAcervo => ({
  id, tipo, nome, origem, tamanho: mb * MB, criado: AGORA - dias * DIA, duracao: 64, ver: tipo === 'video' ? 'video' : 'audio', url: '#', miniatura_url: null,
  usado_em: [], some_em_dias: null, guardado: null, acao: 'apagar', ...x })
let itens: ItemAcervo[] = [
  it('download:1', 'video', 'Live de sábado, parte 1', 'YouTube', 2210, 1, { duracao: 3610, some_em_dias: 2, guardado: false }),
  it('download:2', 'video', 'Viagem de sábado, GoPro', 'Google Drive', 8900, 0.1, { n: 25, guardado: false, usado_em: [{ id: 'l1', nome: 'Vlog: um dia inteiro', livre: false }] }),
  it('download:3', 'audio', 'Podcast sobre investimentos', 'YouTube', 58, 0.4, { duracao: 2400, some_em_dias: 0, guardado: false }),
  it('download:4', 'video', 'Bebê reborn no mercado (versão do TikTok)', 'TikTok', 46, 5, { acao: 'tirar' }),
  it('musica:yt_a', 'audio', 'Funk instrumental', 'Música do YouTube', 3.4, 9, { padrao: true, usado_em: [{ id: 'l2', nome: 'Bebê reborn', livre: true }] }),
  it('musica:l', 'audio', 'Lofi Estrada', 'Música livre', 3.1, 20),
  it('meme:1', 'meme', 'Susto do gato', 'Lista do app', 1.2, 12, { ver: 'video', duracao: 2 }),
  it('meme:2', 'meme', 'Cara de deboche', 'Meme seu', 0.4, 2, { ver: 'imagem', duracao: null }),
  it('efeito:1', 'efeito', 'Whoosh rápido', 'Lista do app', 0.2, 30, { duracao: 1 }),
  it('voz:1', 'voz', 'Minha voz', 'Voz clonada', 1.4, 6, { duracao: 22, nuvem: true }),
  it('fala:1', 'voz', 'Fala galera, hoje eu bati a meta do dia', 'Fala de Minha voz', 0.6, 3, { duracao: 4 }),
].sort((a, b) => b.tamanho - a.tamanho)

const espera = <T,>(r: T) => new Promise<T>((ok) => setTimeout(() => ok(r), 200))
export const apiAcervo = {
  listar: (): Promise<Acervo> => (MOCK ? espera({ itens: [...itens], falhas: [], limpeza_dias: 3 }) : pedir('GET', '/api/acervo')),
  ocupacao: (): Promise<Ocupacao> => (MOCK ? espera({ total: 48200 * MB, partes: [
    { nome: 'Lotes: vídeos prontos, originais e prévias', tamanho: 31000 * MB, para: '/lotes' }, { nome: 'Vídeos e áudios baixados', tamanho: 11200 * MB, para: '/biblioteca' },
    { nome: 'Modelos que ouvem e enxergam os vídeos', tamanho: 5100 * MB, para: null }, { nome: 'Vozes e programas de voz', tamanho: 780 * MB, para: '/voz' },
    { nome: 'Músicas, memes e efeitos', tamanho: 120 * MB, para: '/biblioteca' }] }) : pedir('GET', '/api/acervo/ocupacao')),
  mostrar: (id: string): Promise<{ ok: boolean }> => (MOCK ? espera({ ok: true }) : pedir('POST', '/api/acervo/mostrar', { id })),
  guardar: (id: string, guardado: boolean): Promise<{ ok: boolean }> => {
    if (!MOCK) return pedir('POST', '/api/acervo/guardar', { id, guardado })
    itens = itens.map((i) => (i.id === id ? { ...i, guardado, some_em_dias: guardado ? null : 2 } : i))
    return espera({ ok: true })
  },
  apagar: (id: string): Promise<{ ok: boolean; liberado: number; aviso: string | null }> => {
    if (!MOCK) return pedir('POST', '/api/acervo/apagar', { id })
    const i = itens.find((x) => x.id === id)
    itens = itens.filter((x) => x.id !== id)
    return espera({ ok: true, liberado: i?.acao === 'tirar' ? 0 : i?.tamanho ?? 0, aviso: null })
  },
}
