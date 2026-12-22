// Cores da interface: 4 cores (tema) e 2 fundos (claro e escuro). Os valores vivem em variáveis CSS (index.css, com o guia
// de quais usar no topo). Aqui ficam a troca, a lembrança neste navegador e o atalho para SVG.
// Quem aplica primeiro é o <script> do index.html, antes do CSS: mudou um nome aqui, muda lá (um teste compara os dois).
import { useSyncExternalStore } from 'react'

export type Tema = 'faixa' | 'painel' | 'grafite' | 'brasa'
/** O que a pessoa escolheu. "windows" = acompanha o claro/escuro do Windows. */
export type Fundo = 'escuro' | 'claro' | 'windows'
/** O que está valendo na tela agora. */
export type FundoNaTela = 'escuro' | 'claro'

// Os ids são os de sempre (estão no config.json de quem já usa); os nomes servem para qualquer criador, no claro e no escuro.
export const TEMAS: { id: Tema; nome: string; texto: string }[] = [
  { id: 'brasa', nome: 'Brasa', texto: 'Coral nos botões' },
  { id: 'faixa', nome: 'Mel', texto: 'Amarelo nos botões' },
  { id: 'painel', nome: 'Menta', texto: 'Verde-água nos botões' },
  { id: 'grafite', nome: 'Grafite', texto: 'Sem cor; azul no que está marcado' },
]
/** O tema de uma instalação nova (config.PADRAO do motor); o "padrão" em Cores do app sai daqui. */
export const TEMA_PADRAO: Tema = 'brasa'
export const FUNDO_PADRAO: Fundo = 'escuro'

const CHAVE = 'tema_interface'
const CHAVE_FUNDO = 'fundo_interface'
export const ehTema = (t: unknown): t is Tema => t === 'faixa' || t === 'painel' || t === 'grafite' || t === 'brasa'
export const ehFundo = (f: unknown): f is Fundo => f === 'escuro' || f === 'claro' || f === 'windows'

const lembrar = (chave: string, v: string) => { try { localStorage.setItem(chave, v) } catch { /* sem armazenamento */ } }
const lembrado = (chave: string) => { try { return localStorage.getItem(chave) } catch { return null } }

const consulta = typeof window !== 'undefined' && window.matchMedia ? window.matchMedia('(prefers-color-scheme: light)') : null
const doWindows = (): FundoNaTela => (consulta?.matches ? 'claro' : 'escuro')

export interface Cores { tema: Tema; fundo: Fundo; naTela: FundoNaTela; windows: FundoNaTela }
let atual: Cores = { tema: TEMA_PADRAO, fundo: FUNDO_PADRAO, naTela: 'escuro', windows: 'escuro' }
const ouvintes = new Set<() => void>()

let soltar = 0
/** Escreve as cores na página. Tudo muda no mesmo quadro: as transições dos botões ficam desligadas durante a troca. */
function pintar(novo: Partial<Pick<Cores, 'tema' | 'fundo'>>) {
  const { tema, fundo } = { ...atual, ...novo }
  const windows = doWindows()
  const naTela = fundo === 'windows' ? windows : fundo
  const html = document.documentElement
  if (html.dataset.tema !== tema || html.dataset.fundo !== naTela) {
    html.classList.add('trocando-cores')
    cancelAnimationFrame(soltar)
    soltar = requestAnimationFrame(() => { soltar = requestAnimationFrame(() => html.classList.remove('trocando-cores')) })
  }
  html.dataset.tema = tema
  html.dataset.fundoEscolhido = fundo
  html.dataset.fundo = naTela
  document.querySelector('meta[name="color-scheme"]')?.setAttribute('content', naTela === 'claro' ? 'light' : 'dark')
  if (tema === atual.tema && fundo === atual.fundo && naTela === atual.naTela && windows === atual.windows) return
  atual = { tema, fundo, naTela, windows }
  ouvintes.forEach((f) => f())
}

/** Uma vez, ao abrir (main.tsx): continua do que o index.html já pintou e passa a ouvir o Windows. */
export function iniciarCores() {
  const { tema, fundoEscolhido } = document.documentElement.dataset
  const t = tema ?? lembrado(CHAVE)
  const f = fundoEscolhido ?? lembrado(CHAVE_FUNDO)
  pintar({ tema: ehTema(t) ? t : TEMA_PADRAO, fundo: ehFundo(f) ? f : FUNDO_PADRAO })
  // "Igual ao Windows": trocou lá, troca aqui na hora, sem recarregar nem parar o vídeo
  consulta?.addEventListener('change', () => pintar({}))
}

export function aplicarTema(tema: Tema) {
  lembrar(CHAVE, tema)
  pintar({ tema })
}

export function aplicarFundo(fundo: Fundo) {
  lembrar(CHAVE_FUNDO, fundo)
  pintar({ fundo })
}

// Enquanto a escolha está sendo gravada, a configuração lida do motor ainda pode ser a de antes: não deixa ela voltar na tela.
let gravando = 0
export function segurarCores(): () => void {
  gravando++
  return () => { gravando-- }
}

/** O que está na configuração vale mais que o lembrado neste navegador (outra janela pode ter trocado). */
export function coresDaConfig(tema: unknown, fundo: unknown) {
  if (gravando) return
  if (ehTema(tema)) aplicarTema(tema)
  if (ehFundo(fundo)) aplicarFundo(fundo)
}

/** As cores de agora, para quem precisa saber (a escolha em Configurações). O resto usa só as classes. */
export function useCores(): Cores {
  const agora = () => atual       // duas vezes: na janela e na tela montada fora do navegador (tests/unit/test_174_telas.py)
  return useSyncExternalStore((f) => { ouvintes.add(f); return () => { ouvintes.delete(f) } }, agora, agora)
}

/** Pedaço que fica sempre com as cores do fundo escuro: moldura de vídeo e o que se desenha em cima dela.
 *  <div {...usePalco()}>. Só para o que está sobre a imagem: texto da tela dentro dele sumiria no claro. */
export function usePalco() {
  const { tema } = useCores()
  return { 'data-tema': tema, 'data-fundo': 'escuro' } as const
}

/** Cor do tema para atributos de SVG/estilo: cor('tl-corte'), cor('primario', .3) */
export const cor = (variavel: string, alfa = 1) => `rgb(var(--${variavel}) / ${alfa})`
