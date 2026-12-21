// A libass (a mesma biblioteca que o FFmpeg do motor usa para queimar a legenda) compilada para WebAssembly, rodando
// num worker: a prévia ao vivo desenha o MESMO .ass do vídeo final, sem gerar nada.
//
// Licença: NUNCA importar 'jassub' direto. A entrada principal do pacote traz o rvfc-polyfill, que é GPL-3.0. Aqui
// entram só o worker (MIT) e o .wasm com a cola em JS (libass ISC, FriBidi LGPL-2.1+, FreeType FTL, HarfBuzz MIT),
// que ficam em arquivos separados no dist e podem ser trocados (o que a LGPL pede). Ver TERCEIROS.md.
//
// Quem manda no tempo é quem chama: desenhar(t) recebe o segundo do .ass (= do vídeo montado: sem os cortes, antes da
// velocidade e do replay). Não há ligação com nenhum <video>.
import { proxy, releaseProxy, transfer } from 'abslink'
import { wrap } from 'abslink/w3c'
import WorkerLibass from 'jassub/dist/worker/worker.js?worker'
import urlWasm from 'jassub/dist/wasm/jassub-worker-modern.wasm?url'
import urlCola from 'jassub/dist/wasm/jassub-worker-modern.js?url'

export interface OpcoesLibass {
  /** canvas novo, nunca usado (o controle dele passa para o worker e não volta) */
  canvas: HTMLCanvasElement
  /** conteúdo do .ass */
  ass: string
  /** endereços das fontes citadas no .ass, ex.: /api/fontes/Montserrat-ExtraBold.ttf */
  fontes: string[]
  /** tamanho do desenho em pixels de verdade (já multiplicado pelo devicePixelRatio) */
  largura: number
  altura: number
  /** desiste depois disso (padrão 15 s) */
  limiteMs?: number
}

/** O pedaço do worker do jassub que a gente usa. */
interface Remoto {
  _draw: (tempo: number, forcar?: boolean) => Promise<void>
  _drawCapture: (tempo: number) => Promise<{ data: Uint8ClampedArray; width: number; height: number } | undefined>
  _resizeCanvas: (l: number, a: number, videoL: number, videoA: number) => Promise<void>
  _setColorSpace: (matriz: string, faixaCheia: boolean) => Promise<void>
  setTrack: (ass: string) => Promise<void>
  addFonts: (fontes: string[]) => Promise<boolean>
  [releaseProxy]: () => void
}

/** A build "modern" usa SIMD relaxado (Chrome/Edge 114 ou mais novo). Sem ele, a prévia cai para a legenda simples. */
export function libassFunciona(): boolean {
  try {
    if (typeof Worker === 'undefined' || typeof WebAssembly === 'undefined') return false
    if (!('transferControlToOffscreen' in HTMLCanvasElement.prototype)) return false
    // módulo mínimo com uma instrução i8x16.relaxed_swizzle
    return WebAssembly.validate(Uint8Array.of(
      0x00, 0x61, 0x73, 0x6d, 0x01, 0x00, 0x00, 0x00, 0x01, 0x05, 0x01, 0x60, 0x00, 0x01, 0x7b, 0x03, 0x02, 0x01, 0x00,
      0x0a, 0x2b, 0x01, 0x29, 0x00, 0xfd, 0x0c, ...new Array<number>(16).fill(0), 0xfd, 0x0c, ...new Array<number>(16).fill(0),
      0xfd, 0x80, 0x02, 0x0b))
  } catch {
    return false
  }
}

const absoluto = (u: string) => new URL(u, location.href).href

/** Sem a fonte a libass abre do mesmo jeito e não desenha NADA, calada. Melhor falhar aqui e mostrar a legenda simples.
 *  (O worker baixa de novo, mas do cache: o motor manda guardar as fontes por 7 dias.) */
async function conferirFontes(fontes: string[]): Promise<void> {
  await Promise.all(fontes.map(async (f) => {
    const r = await fetch(f)
    if (!r.ok) throw new Error(`não achei a fonte da legenda: ${f.split('/').pop()}`)
    await r.arrayBuffer()
  }))
}

/** O FFmpeg corta o tempo do quadro no milissegundo; a libass do navegador arredonda. Sem isto, 1 quadro em cada 3 de
 *  uma animação (\t, \fad) sai 1 ms adiante do vídeo final. */
const noMilissegundo = (t: number) => Math.floor(Math.max(0, t) * 1000 + 1e-3) / 1000

export class Libass {
  private remoto!: Remoto
  private readonly worker: Worker
  private readonly fontes: Set<string>
  private ocupado = false
  private pendente: { t: number; forcar: boolean } | null = null
  private morto = false
  /** ms do último desenho, da ordem até o quadro pronto (para medir) */
  ultimoMs = 0

  private constructor(worker: Worker, fontes: string[]) {
    this.worker = worker
    this.fontes = new Set(fontes)
  }

  static async abrir(o: OpcoesLibass): Promise<Libass> {
    if (!libassFunciona()) throw new Error('este navegador não abre a legenda ao vivo')
    const fontes = [...new Set(o.fontes.map(absoluto))]
    await conferirFontes(fontes)
    const worker = new WorkerLibass({ name: 'jassub-worker' })
    const eu = new Libass(worker, fontes)
    let relogio: ReturnType<typeof setTimeout> | undefined
    try {
      const falhou = new Promise<never>((_, recusa) => {
        worker.addEventListener('error', (e) => recusa(new Error(e.message || 'o worker da legenda não abriu')))
        relogio = setTimeout(() => recusa(new Error('a legenda ao vivo demorou demais para abrir')), o.limiteMs ?? 15000)
      })
      const desenho = o.canvas.transferControlToOffscreen()
      desenho.width = o.largura
      desenho.height = o.altura
      const Desenhista = wrap(worker) as unknown as new (...a: unknown[]) => Promise<Remoto>
      eu.remoto = await Promise.race([new Desenhista({
        wasmUrl: absoluto(urlWasm), wasmWorkerUrl: absoluto(urlCola),
        width: o.largura, height: o.altura, subUrl: undefined, subContent: o.ass,
        fonts: fontes, availableFonts: {}, defaultFont: 'inter', debug: false,
        libassMemoryLimit: 128, libassGlyphLimit: 3000, queryFonts: false,
      }, proxy(async () => undefined), transfer(desenho, [desenho])), falhou])
      // 0,0 = "sem tamanho de vídeo": sombra e desfoque na escala do roteiro (PlayRes), como no vídeo final em 1080p
      await Promise.race([eu.remoto._resizeCanvas(o.largura, o.altura, 0, 0), falhou])
      // o vídeo final é sempre BT.709: sem "YCbCr Matrix" no .ass o FFmpeg pinta as cores em BT.601 (o verde #3EE58A sai
      // #2FCE88); com isto a prévia mostra a cor que sai de verdade, com ou sem esse cabeçalho
      await eu.remoto._setColorSpace('bt709', false)
      return eu
    } catch (e) {
      eu.fechar()
      throw e instanceof Error ? e : new Error(String(e))
    } finally {
      clearTimeout(relogio)
    }
  }

  /** Desenha o instante `tempo` (segundos do .ass). Pedidos que chegam durante um desenho viram um só: o último. */
  async desenhar(tempo: number, forcar = false): Promise<void> {
    if (this.morto) return
    if (this.ocupado) {
      this.pendente = { t: tempo, forcar: forcar || !!this.pendente?.forcar }
      return
    }
    this.ocupado = true
    const t0 = performance.now()
    try {
      await this.remoto._draw(noMilissegundo(tempo), forcar)
    } finally {
      this.ultimoMs = performance.now() - t0
      this.ocupado = false
    }
    const p = this.pendente
    this.pendente = null
    if (p) await this.desenhar(p.t, p.forcar)
  }

  /** Troca o .ass inteiro (editou um texto, mudou o estilo) e redesenha o instante. */
  async trocar(ass: string, fontes: string[], tempo: number): Promise<void> {
    if (this.morto) return
    const novas = fontes.map(absoluto).filter((f) => !this.fontes.has(f))
    if (novas.length) {
      await conferirFontes(novas)
      novas.forEach((f) => this.fontes.add(f))
      await this.remoto.addFonts(novas)
    }
    await this.remoto.setTrack(ass)
    await this.desenhar(tempo, true)
  }

  async tamanho(largura: number, altura: number, tempo: number): Promise<void> {
    if (this.morto) return
    await this.remoto._resizeCanvas(largura, altura, 0, 0)
    await this.desenhar(tempo, true)
  }

  /** O quadro em pixels (só para teste e comparação). */
  capturar(tempo: number) {
    return this.remoto._drawCapture(noMilissegundo(tempo))
  }

  fechar(): void {
    if (this.morto) return
    this.morto = true
    try { this.remoto?.[releaseProxy]() } catch { /* o worker já foi */ }
    this.worker.terminate()
  }
}
