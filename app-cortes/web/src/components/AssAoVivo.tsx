import { forwardRef, useEffect, useImperativeHandle, useMemo, useRef, useState } from 'react'
import type React from 'react'
import { Libass } from '../lib/libass'

// A legenda e os textos do vídeo final, ao vivo por cima do player: desenha o MESMO .ass que o motor queima, com a mesma
// libass. O tempo é o do vídeo MONTADO (já sem os cortes; antes da velocidade e do replay, que é onde o motor queima),
// dado por quem usa. Se a libass não abrir neste PC, entra uma legenda simples em HTML (mesmo texto, mesma hora, mesmo
// lugar, cor e fonte parecidas) e `aoFalhar` avisa.

export interface PropsAssAoVivo {
  /** conteúdo do .ass */
  ass: string
  /** segundo do .ass (= do vídeo montado). Com `aoQuadro`, quem manda é o relógio e este campo só vale no começo */
  tempo: number
  /** tamanho na tela (px de CSS), igual ao do vídeo embaixo */
  largura: number
  altura: number
  /** endereços das fontes citadas no .ass, ex.: ['/api/fontes/Montserrat-ExtraBold.ttf'] */
  fontes: string[]
  /** relógio quadro a quadro (usePlayerBase().aoQuadro): a legenda anda sem redesenhar o React */
  aoQuadro?: (f: (tempo: number, montado: number) => void) => () => void
  /** a libass não abriu e entrou a legenda simples (motivo em português) */
  aoFalhar?: (motivo: string) => void
  /** a legenda de verdade está pronta */
  aoAbrir?: () => void
  className?: string
}

export interface ControleAss {
  /** desenha o instante na hora, sem esperar o React */
  desenhar: (tempo: number) => void
  /** quanto o último desenho demorou (ms); 0 com a legenda simples */
  ultimoMs: () => number
  /** mostra outro .ass por enquanto (arrastando um texto); null volta ao de verdade */
  provisorio: (ass: string | null) => void
}

/** Pixels de verdade do desenho: nítido em tela com zoom do Windows, sem passar do tamanho do vídeo final (1080). */
function pixels(largura: number, altura: number) {
  const menor = Math.max(1, Math.min(largura, altura))
  const escala = Math.min(window.devicePixelRatio || 1, Math.max(1, 1080 / menor))
  return { l: Math.max(2, Math.round(largura * escala)), a: Math.max(2, Math.round(altura * escala)) }
}

export const AssAoVivo = forwardRef<ControleAss, PropsAssAoVivo>(function AssAoVivo(
  { ass: assDeVerdade, tempo, largura, altura, fontes, aoQuadro, aoFalhar, aoAbrir, className }, ref) {
  const [outro, setOutro] = useState<string | null>(null)
  const ass = outro ?? assDeVerdade
  const caixa = useRef<HTMLDivElement>(null)
  const motor = useRef<Libass | null>(null)
  const [simples, setSimples] = useState(false)
  const chaveFontes = fontes.join('|')
  // o que estiver valendo na hora em que a libass terminar de abrir (abrir leva ~0,2 a 0,8 s)
  const agora = useRef({ ass, fontes, largura, altura, tempo, aoFalhar, aoAbrir })
  agora.current = { ass, fontes, largura, altura, tempo: aoQuadro ? agora.current.tempo : tempo, aoFalhar, aoAbrir }
  const feito = useRef({ ass: '', l: 0, a: 0 })

  const cair = useRef((e: unknown) => {
    motor.current?.fechar()
    motor.current = null
    setSimples(true)
    agora.current.aoFalhar?.(e instanceof Error ? e.message : String(e))
  }).current

  useImperativeHandle(ref, () => ({
    desenhar: (t: number) => { agora.current.tempo = t; motor.current?.desenhar(t).catch(cair) },
    ultimoMs: () => motor.current?.ultimoMs ?? 0,
    provisorio: setOutro,
  }), [cair])

  // abre uma vez. O canvas nasce aqui (e não no JSX) porque o controle dele vai para o worker e não volta: se o React
  // montar de novo, precisa ser outro
  useEffect(() => {
    if (simples) return
    let vivo = true
    const tela = document.createElement('canvas')
    tela.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;pointer-events:none'
    caixa.current?.append(tela)
    const { l, a } = pixels(agora.current.largura, agora.current.altura)
    const primeiro = agora.current.ass
    Libass.abrir({ canvas: tela, ass: primeiro, fontes: agora.current.fontes, largura: l, altura: a }).then((m) => {
      if (!vivo) { m.fechar(); return }
      motor.current = m
      feito.current = { ass: primeiro, l, a }
      atualizar()
      agora.current.aoAbrir?.()
    }).catch((e) => { if (vivo) cair(e) })
    return () => {
      vivo = false
      motor.current?.fechar()
      motor.current = null
      tela.remove()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [simples])

  // leva para o worker só o que mudou: tamanho, legenda, tempo. Um por vez: arrastando um texto chega um .ass por quadro, e
  // o que ainda não foi desenhado dá lugar ao mais novo
  const andando = useRef(false), denovo = useRef(false)
  const atualizar = () => {
    const m = motor.current
    if (!m) return
    if (andando.current) { denovo.current = true; return }
    const x = agora.current, f = feito.current
    const { l, a } = pixels(x.largura, x.altura)
    const mudouTamanho = l !== f.l || a !== f.a
    const mudouAss = x.ass !== f.ass
    feito.current = { ass: x.ass, l, a }
    const passos = async () => {
      if (mudouTamanho) await m.tamanho(l, a, x.tempo)
      if (mudouAss) await m.trocar(x.ass, x.fontes, x.tempo)
      if (!mudouTamanho && !mudouAss) await m.desenhar(x.tempo)
    }
    andando.current = true
    passos().catch((e) => { if (motor.current === m) cair(e) }).finally(() => {
      andando.current = false
      if (denovo.current) { denovo.current = false; atualizar() }
    })
  }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(atualizar, [ass, chaveFontes, largura, altura, aoQuadro ? 0 : tempo])

  useEffect(() => aoQuadro?.((_tempo, montado) => {
    agora.current.tempo = montado
    motor.current?.desenhar(montado).catch(cair)
  }), [aoQuadro, cair])

  return (
    <div ref={caixa} aria-hidden className={className}
      style={{ position: 'absolute', inset: 0, zIndex: 2, overflow: 'hidden', pointerEvents: 'none' }}>
      {simples && <LegendaSimples ass={ass} tempo={tempo} altura={altura} aoQuadro={aoQuadro} />}
    </div>
  )
})

// ------------------------------------------------------------------ queda: legenda simples em HTML
interface Pedaco { texto: string; cor: string; some: boolean; tam: number; fonte: string }
interface Fala { ini: number; fim: number; x: number; y: number; an: number; partes: Pedaco[] }

const segundos = (t: string) => t.split(':').reduce((s, x) => s * 60 + Number(x), 0)
const corCss = (c: string) => { const h = c.replace(/[&H]/gi, '').padStart(6, '0').slice(-6); return `#${h.slice(4)}${h.slice(2, 4)}${h.slice(0, 2)}` }

/** "Montserrat ExtraBold" -> família e peso das @font-face do app (index.css). */
export function fonteCss(nome: string): React.CSSProperties {
  const m = /^(.*?)(?: 36pt)?(?: (Black|ExtraBold|SemiBold))?$/.exec(nome.trim())
  const peso = { Black: 900, ExtraBold: 800, SemiBold: 600 }[m?.[2] ?? ''] ?? 700
  const familia = m?.[1] === 'Inter' ? 'Inter Variable' : m?.[1]
  return { fontFamily: `"${familia}", "Inter Variable", Inter, sans-serif`, fontWeight: peso }
}

/** Só o necessário do .ass para ler a legenda: hora, lugar, texto, cor, tamanho e palavra ainda escondida. */
export function lerAss(ass: string): { W: number; H: number; falas: Fala[] } {
  const num = (r: RegExp, padrao: number) => Number(r.exec(ass)?.[1] ?? padrao)
  const W = num(/^PlayResX:\s*(\d+)/m, 1080), H = num(/^PlayResY:\s*(\d+)/m, 1920)
  const estilos = new Map<string, { fonte: string; tam: number; cor: string; an: number; mv: number }>()
  for (const m of ass.matchAll(/^Style:\s*(.+)$/gm)) {
    const c = m[1].split(',')
    estilos.set(c[0].trim(), { fonte: c[1], tam: Number(c[2]), cor: corCss(c[3]), an: Number(c[18]) || 2, mv: Number(c[21]) || 0 })
  }
  const falas: Fala[] = []
  for (const m of ass.matchAll(/^Dialogue:\s*\d+,([^,]+),([^,]+),([^,]*),[^,]*,[^,]*,[^,]*,[^,]*,[^,]*,(.*)$/gm)) {
    const e = estilos.get(m[3].trim()) ?? { fonte: 'Inter', tam: 88, cor: '#FFFFFF', an: 2, mv: 70 }
    const texto = m[4].replace(/\\t\((?:[\d.,\s-]*,)?((?:[^()]|\([^()]*\))*)\)/g, '$1')   // animação: vale o estado final
    if (/\\p[1-9]/.test(texto)) continue                                                 // desenho, não é texto
    const pos = /\\pos\(([-\d.]+),([-\d.]+)\)/.exec(texto)
    const an = Number(/\\an(\d)/.exec(texto)?.[1] ?? e.an)
    let cor = e.cor, some = false, tam = e.tam, fonte = e.fonte
    const partes: Pedaco[] = []
    for (const p of texto.split(/(\{[^}]*\})/)) {
      if (p.startsWith('{')) {
        for (const t of p.matchAll(/\\(1?c|alpha|1a|fs(?=\d)|fn|r)(&H[0-9A-F]+&?|[^\\}]*)/gi)) {
          const [, tag, v] = t
          if (tag === 'c' || tag === '1c') cor = corCss(v)
          else if (tag === 'alpha' || tag === '1a') some = parseInt(v.replace(/[&H]/gi, ''), 16) > 200
          else if (tag === 'fs') tam = Number(v) || tam
          else if (tag === 'fn') fonte = v || fonte
          else if (tag === 'r') { cor = e.cor; some = false; tam = e.tam; fonte = e.fonte }
        }
      } else if (p) {
        partes.push({ texto: p.replace(/\\N/g, '\n').replace(/\\h/g, '\u00a0'), cor, some, tam, fonte })
      }
    }
    if (!partes.some((p) => !p.some && p.texto.trim())) continue
    falas.push({
      ini: segundos(m[1]), fim: segundos(m[2]), an, partes,
      x: pos ? Number(pos[1]) : W / 2, y: pos ? Number(pos[2]) : an <= 3 ? H - e.mv : an <= 6 ? H / 2 : e.mv,
    })
  }
  return { W, H, falas }
}

function LegendaSimples({ ass, tempo, altura, aoQuadro }: Pick<PropsAssAoVivo, 'ass' | 'tempo' | 'altura' | 'aoQuadro'>) {
  const { W, H, falas } = useMemo(() => lerAss(ass), [ass])
  const naHora = (t: number) => falas.flatMap((f, i) => (t >= f.ini && t < f.fim ? [i] : [])).join(',')
  const [vivas, setVivas] = useState(() => naHora(tempo))
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => (aoQuadro ? aoQuadro((_t, montado) => setVivas(naHora(montado))) : setVivas(naHora(tempo))), [falas, aoQuadro, aoQuadro ? 0 : tempo])
  const k = altura / H
  return (
    <>
      {vivas.split(',').filter(Boolean).map((i) => falas[Number(i)]).filter(Boolean).map((f, i) => {
        const h = (f.an - 1) % 3, v = Math.floor((f.an - 1) / 3)      // 0 esquerda/baixo, 1 meio, 2 direita/topo
        return (
          <div key={i} data-legenda-simples style={{
            position: 'absolute', left: `${(f.x / W) * 100}%`, top: `${(f.y / H) * 100}%`, whiteSpace: 'pre', lineHeight: 1.2,
            textAlign: h === 0 ? 'left' : h === 1 ? 'center' : 'right', transform: `translate(${-50 * h}%, ${v === 0 ? -100 : v === 1 ? -50 : 0}%)`,
            fontFeatureSettings: 'normal', textShadow: `0 ${2 * k}px ${8 * k}px rgba(0,0,0,.8)`, paintOrder: 'stroke fill', WebkitTextStroke: `${Math.max(1, 6 * k)}px rgba(0,0,0,.85)`,
          }}>
            {f.partes.map((p, j) => (
              // a libass mede a fonte pela altura total da letra (ascendente + descendente): ~0,72 do que o CSS chama de tamanho
              <span key={j} style={{ color: p.cor, opacity: p.some ? 0 : 1, fontSize: p.tam * 0.72 * k, ...fonteCss(p.fonte) }}>{p.texto}</span>
            ))}
          </div>
        )
      })}
    </>
  )
}
