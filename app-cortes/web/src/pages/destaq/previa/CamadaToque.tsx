// Mexer direto no vídeo: clicar num texto ou meme escolhe, arrastar move, a alça do canto muda o tamanho. Só ao soltar vai
// uma mudança para o projeto; até lá a legenda ao vivo e o meme acompanham o dedo.
import { memo, useEffect, useMemo, useRef, useState } from 'react'
import { conflitosZonas } from '../../../components/SobreposicaoZonas'
import { fonteCss } from '../../../components/AssAoVivo'
import type { ControleAss } from '../../../components/AssAoVivo'
import { janelaDoItem, janelaMontada } from '../../../lib/destaq/edl.ts'
import type { Item } from '../../../api/tiposDestaq'
import { useEditor } from '../editor'
import { nomeItem } from '../nomes'
import { assMexido, letraDaLinha, linhasDoAss, linhasDoTexto, playRes } from './assEditar.ts'
import type { LetraAss } from './assEditar.ts'
import { lugarDaMidia, lugarDoTexto } from './lugar.ts'
import type { PlayerEditor } from './usePlayer'

const PASSO = 4                   // px até virar arrasto
const IMA = 1.6                   // % em volta do centro que gruda
const prender = (v: number, a: number, b: number) => Math.min(Math.max(v, a), b)
const r1 = (v: number) => Math.round(v * 10) / 10

interface Alvo { i: Item; de: number; ate: number; montado: boolean; x: number; y: number; larg: number | null; letra: LetraAss | null; linhas: Set<number> }

interface Props {
  p: PlayerEditor; ass: string; legenda: React.RefObject<ControleAss>; trocarAqui: (ass: string) => void
  /** altura do quadro na tela (px) */
  altura: number
  aoAvisar: (t: string) => void
}
export const CamadaToque = memo(function CamadaToque({ p, ass, legenda, trocarAqui, altura, aoAvisar }: Props) {
  const { edl, projeto, selecao, escolher, relogio, mandar, largura, abrirLinha } = useEditor()
  const vertical = projeto.formato === 'vertical'
  const linhas = useMemo(() => linhasDoAss(ass), [ass])
  const [W, H] = useMemo(() => playRes(ass), [ass])
  const alvos = useMemo(() => projeto.itens.flatMap((i): Alvo[] => {
    if (!i.ligado) return []
    // o que cobre o quadro todo se escolhe pela linha do tempo: por cima do vídeo, tomaria todos os cliques
    if (i.tipo === 'midia' && (i.tela_cheia || i.origem === 'animacao')) return []
    if (i.tipo === 'midia' && i.midia !== 'som') {
      const j = janelaDoItem(edl, i), l = lugarDaMidia(i, vertical)
      return j ? [{ i, de: j[0], ate: j[1], montado: false, x: l.x, y: l.y, larg: l.larg, letra: null, linhas: new Set() }] : []
    }
    if (i.tipo !== 'texto') return []
    const j = janelaMontada(edl, i)
    if (!j) return []
    const quais = linhasDoTexto(linhas, i.texto ?? '', j[0], j[1])
    const crua = linhas.find((l) => quais.has(l.i) && l.texto)?.crua
    const letra = crua ? letraDaLinha(ass, crua) : null
    const l = lugarDoTexto(i, vertical)
    return [{ i, de: j[0], ate: j[1], montado: true, x: letra ? (letra.x / W) * 100 : l.x, y: letra ? (letra.y / H) * 100 : l.y, larg: null, letra, linhas: quais }]
  }), [projeto.itens, edl, linhas, ass, W, H, vertical])

  const [vivos, setVivos] = useState('')
  const { aoQuadro } = p
  const puxando = useRef<string | null>(null)
  useEffect(() => aoQuadro((t, m) => {
    if (puxando.current) return
    const k = alvos.filter((a) => { const x = a.montado ? m : t; return x >= a.de - 0.001 && x < a.ate }).map((a) => a.i.id).join('|')
    setVivos((x) => (x === k ? x : k))
  }), [aoQuadro, alvos])

  const guias = useRef<HTMLDivElement>(null)
  const guiar = (x: boolean, y: boolean) => {
    guias.current?.querySelector('[data-eixo="x"]')?.toggleAttribute('data-ligada', x)
    guias.current?.querySelector('[data-eixo="y"]')?.toggleAttribute('data-ligada', y)
  }

  const ids = vivos.split('|')
  const naTela = alvos.filter((a) => ids.includes(a.i.id))
  const escolhido = selecao?.tipo === 'item' ? selecao.id : null

  // os botões do TikTok cobrem o que foi escolhido? Conta o tamanho dele no vídeo, e não o da caixa: o mínimo de 44 px dela, no
  // vídeo pequeno (teclado aberto), passaria por cima das áreas
  const caixa = useRef<HTMLDivElement>(null)
  const chaveAviso = naTela.filter((a) => a.i.id === escolhido).map((a) => `${a.i.id}:${r1(a.x)}:${r1(a.y)}:${a.larg}:${a.letra?.tam}`).join()
  useEffect(() => {
    const el = escolhido ? caixa.current?.querySelector<HTMLElement>(`[data-alvo="${CSS.escape(escolhido)}"]`) : null
    if (!vertical || !el || !caixa.current) { aoAvisar(''); return }
    const a = naTela.find((x) => x.i.id === escolhido)!, q = caixa.current.getBoundingClientRect(), r = el.firstElementChild!.getBoundingClientRect()
    if (!q.width || !r.width) return
    const l = a.larg === null ? (r.width / q.width) * 1080 : a.larg * 10.8, h = (l * r.height) / r.width, x = a.x * 10.8, y = a.y * 19.2
    aoAvisar(conflitosZonas('tiktok', [{ nome: a.i.tipo === 'texto' ? 'o texto' : 'o meme', x0: x - l / 2, x1: x + l / 2, y0: y - h / 2, y1: y + h / 2 }])[0] ?? '')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chaveAviso, escolhido, vertical, altura, aoAvisar])
  useEffect(() => () => aoAvisar(''), [aoAvisar])

  const aplicar = (a: Alvo, x: number, y: number, fator: number, grupo?: string) => {
    const mudou = Math.abs(x - a.x) > 0.05 || Math.abs(y - a.y) > 0.05
    if (a.i.tipo === 'texto') {
      const tamanho = Math.round(prender((a.i.tamanho ?? 100) * fator, 40, 250))
      if (!mudou && tamanho === (a.i.tamanho ?? 100)) return
      // o tamanho muda em volta do mesmo ponto: a posição só vai junto quando a pessoa arrastou
      mandar([{ op: 'texto.mudar', id: a.i.id, ...(mudou ? { pos: { modo: 'livre', x_pct: r1(x), y_pct: r1(y) } } : {}), ...(tamanho !== (a.i.tamanho ?? 100) ? { tamanho } : {}) }], grupo ? { grupo } : undefined)
      if (a.linhas.size) trocarAqui(assMexido(ass, linhas, a.linhas, ((x - a.x) / 100) * W, ((y - a.y) / 100) * H, tamanho / (a.i.tamanho ?? 100)))
    } else {
      const larg = r1(prender((a.larg ?? 40) * fator, 6, 100))
      if (!mudou && larg === a.larg) return
      mandar([{ op: 'midia.mudar', id: a.i.id, pos: { modo: 'livre', x_pct: r1(x), y_pct: r1(y), larg_pct: larg } }], grupo ? { grupo } : undefined)
    }
  }

  const puxar = (e: React.PointerEvent<HTMLElement>, a: Alvo, alca: boolean) => {
    if (e.button !== 0) return
    e.stopPropagation()
    const el = (e.currentTarget as HTMLElement).closest<HTMLElement>('.dc-alvo')!, quadro = caixa.current!.getBoundingClientRect()
    const alvo = e.currentTarget as HTMLElement
    const x0 = e.clientX, y0 = e.clientY
    const cx = quadro.left + (a.x / 100) * quadro.width, cy = quadro.top + (a.y / 100) * quadro.height
    const longe0 = Math.max(12, Math.hypot(x0 - cx, y0 - cy))
    const agora = p.player.current?.montado ?? 0
    const midia = a.larg !== null ? caixa.current!.parentElement!.querySelector<HTMLElement>(`[data-midia="${CSS.escape(a.i.id)}"]`) : null
    let x = a.x, y = a.y, fator = 1, comecou = false, raf = 0
    alvo.setPointerCapture(e.pointerId)
    const desenhar = () => {
      raf = 0
      el.style.left = `${x}%`; el.style.top = `${y}%`
      if (a.larg !== null) {
        const l = `${a.larg * fator}%`
        el.style.width = l
        if (midia) { midia.style.left = `${x}%`; midia.style.top = `${y}%`; midia.style.width = l }
      } else {
        const s = el.querySelector<HTMLElement>('span')!
        s.style.fontSize = `${Number(s.dataset.px) * fator}px`
        if (a.linhas.size) legenda.current?.provisorio(assMexido(ass, linhas, a.linhas, ((x - a.x) / 100) * W, ((y - a.y) / 100) * H, fator, agora))
      }
    }
    const mover = (ev: PointerEvent) => {
      const dx = ev.clientX - x0, dy = ev.clientY - y0
      if (!comecou) {
        if (Math.hypot(dx, dy) < PASSO) return
        comecou = true
        puxando.current = a.i.id
        relogio.pausar()
        el.toggleAttribute('data-puxando', true)
        // no celular, abrir os ajustes muda o tamanho da prévia: só depois de soltar
        if (escolhido !== a.i.id && largura !== 'celular') escolher({ tipo: 'item', id: a.i.id })
      }
      if (alca) {
        fator = Math.hypot(ev.clientX - cx, ev.clientY - cy) / longe0
        fator = a.larg !== null ? prender(fator, 6 / a.larg, 100 / a.larg) : prender(fator, 40 / (a.i.tamanho ?? 100), 250 / (a.i.tamanho ?? 100))
      } else {
        x = prender(a.x + (dx / quadro.width) * 100, 2, 98)
        y = prender(a.y + (dy / quadro.height) * 100, 2, 98)
        const gx = !ev.altKey && Math.abs(x - 50) < IMA, gy = !ev.altKey && Math.abs(y - 50) < IMA
        if (gx) x = 50
        if (gy) y = 50
        guiar(gx, gy)
      }
      if (!raf) raf = requestAnimationFrame(desenhar)
    }
    const esc = (ev: KeyboardEvent) => { if (ev.key === 'Escape') { ev.preventDefault(); ev.stopImmediatePropagation(); fim(ev) } }
    const fim = (ev: Event) => {
      alvo.removeEventListener('pointermove', mover); alvo.removeEventListener('pointerup', fim); alvo.removeEventListener('pointercancel', fim)
      window.removeEventListener('keydown', esc, true); window.removeEventListener('blur', fim)
      cancelAnimationFrame(raf)
      guiar(false, false)
      puxando.current = null
      el.removeAttribute('data-puxando')
      if (!comecou) { if (ev.type === 'pointerup') escolherNoVideo(a); return }
      if (ev.type === 'pointerup') { aplicar(a, x, y, fator); if (largura === 'celular') escolherNoVideo(a) }
      else { x = a.x; y = a.y; fator = 1; desenhar() }
      legenda.current?.provisorio(null)
    }
    alvo.addEventListener('pointermove', mover); alvo.addEventListener('pointerup', fim); alvo.addEventListener('pointercancel', fim)
    window.addEventListener('keydown', esc, true); window.addEventListener('blur', fim)
  }

  // no celular, os ajustes ficam no lugar da linha do tempo: tocar no vídeo leva a eles
  const escolherNoVideo = (a: Alvo) => {
    // a prévia muda de tamanho com o dedo ainda em cima: o clique que vem depois cairia no vídeo e daria play
    if (largura === 'celular') {
      const engolir = (e: Event) => e.stopPropagation()
      window.addEventListener('click', engolir, { capture: true, once: true })
      setTimeout(() => window.removeEventListener('click', engolir, true), 300)
    }
    escolher({ tipo: 'item', id: a.i.id })
    abrirLinha(false)
  }

  const teclas = (e: React.KeyboardEvent, a: Alvo) => {
    const d = e.shiftKey ? 5 : 1
    const s = { ArrowLeft: [-d, 0], ArrowRight: [d, 0], ArrowUp: [0, -d], ArrowDown: [0, d] }[e.key]
    if (e.ctrlKey || e.metaKey || e.altKey) return
    if (s) aplicar(a, prender(a.x + s[0], 2, 98), prender(a.y + s[1], 2, 98), 1, `lugar-${a.i.id}`)
    else if (e.key === '+' || e.key === '=' || e.key === '-') aplicar(a, a.x, a.y, e.key === '-' ? 1 / 1.1 : 1.1, `tamanho-${a.i.id}`)
    else if (e.key === 'Enter') escolherNoVideo(a)
    else if (e.key === ' ') { if (!e.repeat) relogio.alternar() }
    else return
    e.preventDefault()
  }

  return (
    <div ref={caixa} className="dc-camada z-[5]">
      <div ref={guias} aria-hidden><i className="dc-guia" data-eixo="x" /><i className="dc-guia" data-eixo="y" /></div>
      {naTela.map((a) => {
        const f = a.letra, px = ((f?.tam ?? 124) * 0.72 * altura) / H, marcado = a.i.id === escolhido
        return (
          <div key={a.i.id} data-alvo={a.i.id} data-escolhido={marcado || undefined} role="button" tabIndex={0} aria-pressed={marcado}
            aria-label={`${a.i.tipo === 'texto' ? 'Texto' : 'Meme'} ${nomeItem(a.i)}. Arraste para mudar de lugar, ou use as setas; mais e menos mudam o tamanho`}
            className="dc-alvo pointer-events-auto" style={{ left: `${a.x}%`, top: `${a.y}%`, transform: 'translate(-50%, -50%)', ...(a.larg !== null ? { width: `${a.larg}%` } : {}), ...(largura === 'celular' ? { minWidth: 44, minHeight: 44 } : {}) }}
            onMouseDown={(e) => e.preventDefault()} onPointerDown={(e) => puxar(e, a, false)} onClick={(e) => e.stopPropagation()} onKeyDown={(e) => teclas(e, a)}>
            {a.larg === null
              ? <span aria-hidden data-px={px} style={{ fontSize: px, ...fonteCss(f?.fonte ?? 'Montserrat Black'), padding: '0 .18em' }}>{(f?.linhas ?? [a.i.texto ?? '']).join('\n')}</span>
              : <CaixaMidia id={a.i.id} raiz={caixa} vez={vivos} />}
            {marcado && <i className="dc-alca" aria-hidden onPointerDown={(e) => puxar(e, a, true)} />}
          </div>
        )
      })}
    </div>
  )
})

/** Fica do tamanho do meme de verdade (a imagem tem a altura que tiver). */
function CaixaMidia({ id, raiz, vez }: { id: string; raiz: React.RefObject<HTMLDivElement>; vez: string }) {
  const ref = useRef<HTMLDivElement>(null)
  const [ar, setAr] = useState(1)
  useEffect(() => {
    const el = raiz.current?.parentElement?.querySelector<HTMLElement>(`[data-midia="${CSS.escape(id)}"]`)
    if (!el) return
    const medir = () => { if (el.offsetHeight > 4) setAr(el.offsetWidth / el.offsetHeight) }
    medir()
    const o = new ResizeObserver(medir)
    o.observe(el)
    return () => o.disconnect()
  }, [id, raiz, vez])
  return <div ref={ref} style={{ width: '100%', aspectRatio: String(ar) }} />
}
