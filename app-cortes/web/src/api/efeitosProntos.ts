// Efeitos prontos, animações do app e logo própria (1.5.0). Contrato em docs/API.md (seção "Efeitos prontos").
// No modo de demonstração (?mock=1) responde com dados de exemplo (efeitosProntosMock.ts).
import { MOCK, enviarArquivo, pedirAoApp } from './client'

export type CategoriaEfeito = 'sons' | 'overlays' | 'transicoes' | 'elementos'
export type StatusEfeito = 'a_conferir' | 'aprovado' | 'fora'

export interface SegurancaEfeito {
  sha256: string
  tamanho: number | null
  /** mp4, mp3, png... (pela assinatura dos primeiros bytes) */
  tipo_real: string | null
  /** resultado do Windows Defender ("só no Windows" fora dele) */
  antivirus: string
  conferido_em: number | null
  /** o sha256 bateu com o conferido na lista curada */
  hash_da_lista: boolean
  host: string | null
}

export interface EfeitoPronto {
  id: string
  nome: string
  categoria: CategoriaEfeito
  fonte: string
  fonte_nome: string
  /** importado de um pack da pessoa */
  proprio: boolean
  pack: string | null
  url_pagina: string | null
  host: string | null
  licenca: string
  licenca_url: string | null
  atribuicao_obrigatoria: boolean
  credito: string | null
  autor?: string | null
  etiquetas: string[]
  duracao: number | null
  resolucao: string | null
  orientacao: string | null
  fundo: string | null
  tem_audio: boolean
  /** como entra no vídeo: screen, multiply, colorkey, alfa, sobrepor_inteiro, som... */
  modo: string
  dica: string
  tamanho_bytes: number | null
  status: StatusEfeito
  baixado: boolean
  baixando: 'fila' | 'baixando' | null
  erro: string | null
  arquivo_url: string | null
  seguranca: SegurancaEfeito | null
}

export interface FilaEfeitos { ativa: boolean; atual: string | null; pendentes: number; total: number; feitos: number; erros: number }

export interface PackImportado { id: string; nome: string; importado_em: number; n: number; recusados: number; licenca_texto: string }

export interface BibliotecaEfeitos {
  itens: EfeitoPronto[]
  fila: FilaEfeitos
  pasta: string
  categorias: CategoriaEfeito[]
  /** sites oficiais de onde o app baixa */
  hosts: string[]
  packs: PackImportado[]
  /** Windows Defender encontrado neste PC (confere cada arquivo novo) */
  defender: boolean
}

export interface RelatorioPack {
  pack: string
  importados: { arquivo: string; id: string }[]
  recusados: { arquivo: string; motivo: string }[]
  repetidos: number
  ignorados: number
  licenca_texto: string
}

export type IdAnimacao = 'contador_rs' | 'seta' | 'circulo' | 'curte_segue' | 'sininho' | 'moldura_rec'

export interface Animacao {
  id: IdAnimacao
  nome: string
  descricao: string
  /** onde entra no "automático" */
  auto: string
  /** duração padrão (s); null = o vídeo todo (REC) */
  dur: number | null
  /** aponta para um ponto da tela (seta, círculo) */
  alvo: boolean
  /** em cima (acima da cabeça) ou embaixo (entre o rosto e a legenda) */
  lugar: boolean
  /** usa um valor em reais */
  valor: boolean
}

/** Um efeito pronto ou animação dentro de um corte (Corte.extras). Tempos do VÍDEO FINAL (depois de tirar as pausas). */
export interface ExtraCorte {
  uid: string
  tipo: 'efeito' | 'animacao'
  id: string
  /** "auto" ou segundos do vídeo final */
  quando: 'auto' | number
  duracao?: number
  lugar?: 'alto' | 'baixo'
  alvo?: { x_pct: number; y_pct: number }
  /** R$ subindo: o valor (vazio = o que ele fala) */
  valor?: number
}

export interface LogoAparencia {
  mostrar: boolean
  /** 6–18% da largura do vídeo (guia de estilo: até 18%) */
  largura_pct: number
  posicao: 'sup_esq' | 'sup_dir'
  /** 70–85% */
  opacidade_pct: number
}

export interface InfoLogo { url: string | null; largura: number | null; altura: number | null; transparente?: boolean }

export const LOGO_PADRAO: LogoAparencia = { mostrar: false, largura_pct: 12, posicao: 'sup_dir', opacidade_pct: 80 }

async function pedirE<T>(metodo: string, caminho: string, corpo?: unknown): Promise<T> {
  if (MOCK) return import('./efeitosProntosMock').then((m) => m.responderMockEfeitos(metodo, caminho, corpo) as Promise<T>)
  return pedirAoApp<T>(metodo, caminho, corpo)
}

function enviar<T>(rota: string, f: File, p?: (x: number) => void, campos?: Record<string, string>): { promessa: Promise<T>; cancelar: () => void } {
  if (!MOCK) return enviarArquivo(rota, f, p, campos) as { promessa: Promise<T>; cancelar: () => void }
  let cancelado = false
  const promessa = new Promise<T>((res, rej) => {
    let x = 0
    const passo = () => {
      if (cancelado) return rej(new Error('Envio cancelado.'))
      x = Math.min(1, x + 0.2)
      p?.(x)
      if (x >= 1) import('./efeitosProntosMock').then((m) => res(m.uploadMockEfeitos(rota, f) as T)).catch(rej)
      else setTimeout(passo, 140)
    }
    setTimeout(passo, 100)
  })
  return { promessa, cancelar: () => { cancelado = true } }
}

export const apiEfeitos = {
  biblioteca: () => pedirE<BibliotecaEfeitos>('GET', '/api/efeitos_prontos'),
  baixar: (o: { ids?: string[]; categoria?: CategoriaEfeito; todos?: boolean; refazer?: boolean }) =>
    pedirE<{ na_fila: number; fila: FilaEfeitos }>('POST', '/api/efeitos_prontos/baixar', o),
  parar: () => pedirE<{ tirados: number; fila: FilaEfeitos }>('POST', '/api/efeitos_prontos/parar'),
  editar: (id: string, d: { status?: StatusEfeito; nome?: string; categoria?: CategoriaEfeito; credito?: string }) =>
    pedirE<EfeitoPronto>('PUT', `/api/efeitos_prontos/${encodeURIComponent(id)}`, d),
  apagar: (id: string) => pedirE<{ item: EfeitoPronto | null }>('DELETE', `/api/efeitos_prontos/${encodeURIComponent(id)}`),
  importarZip: (f: File, p?: (x: number) => void) =>
    enviar<BibliotecaEfeitos & { relatorio: RelatorioPack }>('/api/efeitos_prontos/importar', f, p, { nome: f.name.replace(/\.zip$/i, '') }),
  importarPasta: (caminho: string) =>
    pedirE<BibliotecaEfeitos & { relatorio: RelatorioPack }>('POST', '/api/efeitos_prontos/importar_pasta', { caminho }),
  /** Janela do Windows para escolher a pasta do pack (vazio = cancelou). */
  escolherPastaPack: () => pedirE<{ caminho: string }>('POST', '/api/escolher_pasta?para=pack'),
  animacoes: () => pedirE<Animacao[]>('GET', '/api/animacoes'),
  infoLogo: () => pedirE<InfoLogo>('GET', '/api/aparencia/logo/info'),
  enviarLogo: (f: File, p?: (x: number) => void) => enviar<InfoLogo>('/api/aparencia/logo', f, p),
  apagarLogo: () => pedirE<InfoLogo>('DELETE', '/api/aparencia/logo'),
}

/** Vídeo curto da animação num fundo de exemplo (null no modo de demonstração: a tela mostra o desenho). */
export function urlPreviaAnimacao(id: IdAnimacao, p: { valor?: number; x_pct?: number; y_pct?: number; lugar?: string } = {}): string | null {
  if (MOCK) return null
  const q = Object.entries(p).filter(([, v]) => v !== undefined && v !== null && v !== '')
    .map(([k, v]) => `${k}=${encodeURIComponent(String(v))}`).join('&')
  return `/api/animacoes/${id}/previa.mp4${q ? `?${q}` : ''}`
}

export const ROTULO_CATEGORIA: Record<CategoriaEfeito, string> = {
  sons: 'Sons', overlays: 'Overlays', transicoes: 'Transições', elementos: 'Elementos',
}

/** Uma frase curta (para leiga) de como o efeito entra no vídeo. */
export function comoEntra(e: Pick<EfeitoPronto, 'modo' | 'categoria' | 'fundo'>): string {
  if (e.categoria === 'sons') return 'Toca por baixo da voz, mais baixo que ela.'
  switch (e.modo) {
    case 'screen': case 'screen_rapido': case 'lumakey':
      return e.fundo === 'branco' ? 'O branco some e só o desenho escuro fica por cima.' : 'O fundo preto some e só o brilho fica por cima do vídeo.'
    case 'multiply': return 'O fundo branco some e só o desenho escuro fica por cima.'
    case 'colorkey': case 'colorkey_duplo': return 'O fundo verde some (chroma key).'
    case 'colorkey_preto': return 'O fundo preto some e o resto fica opaco.'
    case 'alfa': return 'Já vem recortado (fundo transparente): entra no lugar escolhido.'
    case 'cartao': return 'Entra como um cartão com borda branca no lugar escolhido.'
    default: return 'Cobre a tela inteira por poucos segundos.'
  }
}

let seq = 0
export const novoUid = () => `x${Date.now().toString(36)}${(seq++).toString(36)}`

/** "auto" → "Automático"; 12.4 → "0:12" */
export function rotuloQuando(q: 'auto' | number): string {
  if (q === 'auto') return 'Automático'
  const s = Math.max(0, Math.round(q))
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}
