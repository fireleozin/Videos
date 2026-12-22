// A fala do vídeo em texto: ler, achar, riscar, corrigir e cortar. Só desenha as frases perto da vista (3.000 palavras num
// PC fraco) e a palavra da vez é marcada pelo relógio, sem passar pelo React.
import { useEffect, useMemo, useRef, useState } from 'react'
import { LocateFixed, MicOff } from 'lucide-react'
import { Botao, ErroCarregar, Esqueleto, Vazio } from '../../components/ui'
import { useEditor } from './editor'
import { paraOrigem } from '../../lib/destaq/edl.ts'
import { semFoco } from './paineis/comum'
import { criarEscolha, montarFala, narracoesDe, ordemDosVideos, palavraDaVez, pontoFinal } from './paineis/fala'
import type { LinhaFala } from './paineis/fala'
import { BarraFala, useAcoesFala } from './paineis/FalaBarra'
import { Bloco, CtxFala } from './paineis/FalaLista'
import { FalaTopo } from './paineis/FalaTopo'

const POR_BLOCO = 8
const DESCANSO = 3500

export function PainelFala() {
  const ed = useEditor()
  const { projeto, fala, edl, relogio, preparo, mandar, largura, setAba, escreverNoChat } = ed
  const celular = largura === 'celular'
  const caixa = useRef<HTMLDivElement>(null)
  const escolha = useMemo(criarEscolha, [])
  // só o que mexe na fala refaz o texto
  const chave = JSON.stringify([projeto.trechos, projeto.riscos, projeto.legenda, projeto.volumes, narracoesDe(projeto).map((i) => [i.id, i.nome, i.linha, i.comeco, i.dur])])
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const modelo = useMemo(() => montarFala(projeto, fala ?? {}, edl), [chave, fala, edl])
  const blocos = useMemo(() => {
    const out: LinhaFala[][] = []
    modelo.linhas.forEach((l, k) => { if (k % POR_BLOCO === 0) out.push([l]); else out[out.length - 1].push(l) })
    return out
  }, [modelo])
  const agora = useRef({ modelo, edl, blocos })
  agora.current = { modelo, edl, blocos }
  const irPara = useRef((quem: string, s: number) => { const x = agora.current; relogio.ir(pontoFinal(x.modelo, x.edl, quem, s)) }).current
  useNarracaoOuvida()
  // a fala cresceu (ainda ouvindo): as posições mudam, a escolha não vale mais
  useEffect(() => escolha.por({ a: -1, b: -1, foco: -1, arrastando: false }), [fala, escolha])

  // ---------------------------------------------------------------- rolar até uma palavra (o bloco dela pode não estar desenhado)
  const forcar = useRef(new Map<number, () => void>())
  const mostrarPalavra = useRef((k: number, sempre: boolean, focar = false) => { void k; void sempre; void focar })
  mostrarPalavra.current = (k, sempre, focar = false) => {
    const el = caixa.current
    if (!el || k < 0) return
    const bloco = agora.current.blocos.findIndex((b) => b.some((l) => l.tipo === 'frase' && l.de <= k && k <= l.ate))
    if (bloco < 0) return
    forcar.current.get(bloco)?.()
    const p = el.querySelector<HTMLElement>(`[data-k="${k}"]`)
    if (!p) return
    if (focar) p.focus({ preventScroll: true })
    const r = p.getBoundingClientRect(), c = el.getBoundingClientRect()
    if (!sempre && r.top > c.top + 24 && r.bottom < c.bottom - Math.min(80, c.height * 0.3)) return
    meuRolar.current = Date.now()
    el.scrollTop += r.top - c.top - c.height * 0.35
  }
  const meuRolar = useRef(0)

  // ---------------------------------------------------------------- a palavra da vez
  const vez = useRef(-2)
  const mexeu = useRef(0)
  const [solto, setSolto] = useState(false)
  const marcar = useRef((k: number) => { void k })
  marcar.current = (k) => {
    caixa.current?.querySelector('[data-agora]')?.removeAttribute('data-agora')
    if (k >= 0) caixa.current?.querySelector(`[data-k="${k}"]`)?.setAttribute('data-agora', '')
  }
  useEffect(() => relogio.assinar((t) => {
    const { modelo: m, edl: e } = agora.current
    const o = paraOrigem(e, t)
    const k = palavraDaVez(m, e, t, o)
    if (k === vez.current) return
    vez.current = k
    // fora do desenho do React: mostrar a palavra pode ter de desenhar o pedaço dela na hora
    queueMicrotask(() => {
      const quieto = Date.now() - mexeu.current > DESCANSO
      if (quieto && !escolha.ler().arrastando) {
        // antes da primeira palavra do vídeo; vídeo sem nenhuma (não deu para ouvir) não leva a lista para o seguinte
        const f = o ? m.faixas[o.video] : undefined
        mostrarPalavra.current(k >= 0 ? k : f && f[1] > f[0] ? f[0] : -1, false)
      }
      marcar.current(k)
    })
  }), [relogio, escolha])
  // redesenhou: a marca some junto com o que o React trocou
  useEffect(() => { marcar.current(vez.current) }, [modelo])
  useEffect(() => {
    const el = caixa.current
    if (!el) return
    const pessoa = () => { mexeu.current = Date.now(); setSolto(relogio.tocando) }
    const rolou = () => { if (Date.now() - meuRolar.current > 150 && el.matches(':hover')) mexeu.current = Date.now() }
    el.addEventListener('wheel', pessoa, { passive: true })
    el.addEventListener('touchmove', pessoa, { passive: true })
    el.addEventListener('scroll', rolou, { passive: true })
    const parar = relogio.assinarEstado((v) => { if (!v) setSolto(false) })
    return () => { el.removeEventListener('wheel', pessoa); el.removeEventListener('touchmove', pessoa); el.removeEventListener('scroll', rolou); parar() }
  }, [relogio, fala])
  const voltarParaAgulha = () => { mexeu.current = 0; setSolto(false); mostrarPalavra.current(Math.max(0, vez.current), true) }

  // ---------------------------------------------------------------- escolher palavras: arrastar, Shift+clique, toque e teclado
  const acoes = useAcoesFala(escolha, modelo)
  const kDe = (alvo: EventTarget | null) => { const x = (alvo as Element | null)?.closest?.('[data-k]'); return x ? Number(x.getAttribute('data-k')) : -1 }
  const ir = (k: number) => { const w = agora.current.modelo.palavras[k]; if (w) irPara(w.video, w.ini + 0.01) }
  const soLer = (k: number) => modelo.narracoes.some((i) => i.id === modelo.palavras[k]?.video)
  const prender = (de: number, k: number) => { const [a, b] = modelo.faixas[modelo.palavras[de].video]; return Math.min(Math.max(k, a), b - 1) }
  const dedo = useRef(false)
  // trocar de aba (ou de janela) no meio do arrasto encerra o arrasto
  const largar = useRef<(() => void) | null>(null)
  useEffect(() => () => largar.current?.(), [])
  const aoApertar = (e: React.PointerEvent) => {
    dedo.current = e.pointerType === 'touch'
    if (dedo.current || e.button) return
    mexeu.current = Date.now()        // quem clicou já está vendo: a lista não anda
    const k = kDe(e.target)
    if (k < 0) { if (!(e.target as Element).closest('button')) escolha.por({ a: -1, b: -1 }); return }
    if (soLer(k)) { escolha.por({ a: -1, b: -1, foco: k }); ir(k); return }
    const antes = escolha.ler()
    if (e.shiftKey && antes.a >= 0) { e.preventDefault(); escolha.por({ b: prender(antes.a, k), foco: k }); return }
    escolha.por({ a: k, b: k, foco: k, arrastando: true })
    let x = e.clientX, y = e.clientY
    const pegar = () => { const n = kDe(document.elementFromPoint(x, y)); if (n >= 0) escolha.por({ b: prender(k, n) }) }
    const mover = (v: PointerEvent) => { x = v.clientX; y = v.clientY; pegar() }
    // na beirada, a lista anda sozinha
    const anda = setInterval(() => {
      if (!caixa.current) return
      const c = caixa.current.getBoundingClientRect(), d = y > c.bottom - 24 ? 14 : y < c.top + 24 ? -14 : 0
      if (d) { mexeu.current = Date.now(); caixa.current.scrollTop += d; pegar() }
    }, 40)
    const parar = () => {
      clearInterval(anda)
      largar.current = null
      window.removeEventListener('pointermove', mover); window.removeEventListener('pointerup', fim); window.removeEventListener('pointercancel', fim); window.removeEventListener('blur', fim)
    }
    const fim = () => {
      parar()
      const s = escolha.ler(), w = agora.current.modelo.palavras[k]
      if (s.a === s.b && w?.risco) { mandar([{ op: 'fala.devolver', id: w.risco }]); escolha.por({ a: -1, b: -1, arrastando: false }) } else escolha.por({ arrastando: false })
      ir(Math.min(s.a, s.b))
    }
    window.addEventListener('pointermove', mover); window.addEventListener('pointerup', fim); window.addEventListener('pointercancel', fim); window.addEventListener('blur', fim)
    largar.current = parar
  }
  const aoClicar = (e: React.MouseEvent) => {
    if (!dedo.current) return
    mexeu.current = Date.now()
    const k = kDe(e.target), s = escolha.ler()
    if (k < 0) { if (!(e.target as Element).closest('button')) escolha.por({ a: -1, b: -1 }); return }
    if (soLer(k)) { escolha.por({ a: -1, b: -1, foco: k }); ir(k); return }
    const w = modelo.palavras[k]
    if (w.risco && s.a < 0) { mandar([{ op: 'fala.devolver', id: w.risco }]); ir(k); return }
    const [a, b] = [Math.min(s.a, s.b), Math.max(s.a, s.b)]
    const mesma = s.a >= 0 && modelo.linhas.some((l) => l.tipo === 'frase' && l.de <= a && l.ate >= b && l.de <= k && l.ate >= k)
    // toque em outra palavra da mesma frase: pega até ela
    if (mesma && (k < a || k > b)) escolha.por({ a: k < a ? b : a, b: k, foco: k })
    else { escolha.por({ a: k, b: k, foco: k }); ir(k) }
  }
  const aoTeclar = (e: React.KeyboardEvent) => {
    if (e.ctrlKey || e.metaKey || e.altKey || (e.target as Element).closest('button, input')) return
    const s = escolha.ler(), ps = modelo.palavras
    const daqui = kDe(e.target) >= 0 ? kDe(e.target) : s.foco >= 0 ? s.foco : Math.max(0, vez.current)
    const viva = (k: number, d: number) => { while (ps[k]?.cortada) k += d; return ps[k] ? k : -1 }
    const frases = () => modelo.linhas.filter((l): l is Extract<LinhaFala, { tipo: 'frase' }> => l.tipo === 'frase')
    let k = -1
    if (e.key === 'ArrowRight') k = viva(daqui + 1, 1)
    else if (e.key === 'ArrowLeft') k = viva(daqui - 1, -1)
    else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      const fs = frases(), i = fs.findIndex((f) => f.de <= daqui && daqui <= f.ate), f = fs[i + (e.key === 'ArrowDown' ? 1 : -1)]
      k = f ? f.de : -1
    } else if ((e.key === 'Enter' || e.key === ' ') && kDe(e.target) >= 0) { e.preventDefault(); if (soLer(daqui)) ir(daqui); else if (ps[daqui].risco) mandar([{ op: 'fala.devolver', id: ps[daqui].risco! }]); else { escolha.por({ a: daqui, b: daqui, foco: daqui }); ir(daqui) } return } else if ((e.key === 'Delete' || e.key === 'Backspace') && s.a >= 0) { e.preventDefault(); void acoes.riscar(); return } else if (e.key === 'Escape' && s.a >= 0) { e.preventDefault(); e.stopPropagation(); escolha.por({ a: -1, b: -1 }); return } else return
    e.preventDefault()
    if (k < 0) return
    mexeu.current = Date.now()
    if (e.shiftKey && !soLer(daqui)) { const a = s.a >= 0 ? s.a : daqui; k = prender(a, k); escolha.por({ a, b: k, foco: k }) } else escolha.por({ a: -1, b: -1, foco: k })
    mostrarPalavra.current(k, false, true)
  }

  // ---------------------------------------------------------------- desenho
  const videos = ordemDosVideos(projeto)
  const ouvindo = videos.findIndex((v) => preparo[v.id]?.fala.estado === 'fazendo')
  const muitos = videos.length > 1
  if (!fala && ed.falaErro) return <ErroCarregar compacto titulo="Não consegui abrir a fala" erro="O vídeo e o que você já fez estão guardados." tentar={() => ed.controle.buscarFala()} className="m-3" />
  if (!fala) return <div className="space-y-3 p-3" role="status" aria-label="Abrindo a fala"><Esqueleto className="h-9 w-full" /><Esqueleto className="h-24 w-full" /><Esqueleto className="h-24 w-full" /></div>
  const calados = !modelo.narracoes.length && videos.length > 0 && videos.every((v) => fala[v.id]?.estado === 'sem_fala')
  if (calados) {
    return (
      <div className="min-h-0 flex-1 overflow-y-auto p-3">
        <Vazio icone={MicOff} className="border-0 px-2 py-6" titulo="Ninguém fala neste vídeo"
          texto="Tudo bem: pare o vídeo no ponto certo e diga no chat o que quer. Por exemplo: “escreve 180 °C aqui”."
          acao={<Botao onClick={() => { escreverNoChat('escreve 180 °C aqui'); if (largura !== 'pc') setAba('chat') }}>Escrever no chat</Botao>} />
      </div>
    )
  }
  return (
    <CtxFala.Provider value={{ escolha, modelo, edl, celular, preparo, muitos, forcar, mandar, irPara, marcar: () => marcar.current(vez.current) }}>
      <div className="dc-toque flex min-h-0 flex-1 flex-col">
        <FalaTopo modelo={modelo} escolha={escolha} ouvindo={ouvindo >= 0 ? { n: ouvindo + 1, de: videos.length, feito: Math.min(1, (preparo[videos[ouvindo].id]?.fala.ate_s ?? 0) / videos[ouvindo].dur) } : null} mostrar={(k) => { mexeu.current = 0; mostrarPalavra.current(k, true); ir(k) }}
          espiar={(k) => { mexeu.current = Date.now(); setSolto(relogio.tocando); mostrarPalavra.current(k, false) }} />
        <div className="relative min-h-0 flex-1">
          <div ref={caixa} tabIndex={0} role="group" aria-label="Fala do vídeo. Setas andam pelas palavras, Shift escolhe várias, Delete risca"
            className="dc-fala absolute inset-0 overflow-y-auto px-2 pb-4 pt-1 outline-none focus-visible:shadow-[inset_0_0_0_2px_rgb(var(--foco))]"
            onPointerDown={aoApertar} onClick={aoClicar} onKeyDown={aoTeclar}>
            {blocos.map((b, i) => <Bloco key={i} n={i} linhas={b} raiz={caixa} />)}
          </div>
          {solto && <Botao tam="sm" icone={LocateFixed} className="absolute bottom-3 left-1/2 -translate-x-1/2 shadow-flutua" {...semFoco} onClick={voltarParaAgulha}>Ir para onde o vídeo está</Botao>}
        </div>
        <BarraFala escolha={escolha} modelo={modelo} caixa={caixa} acoes={acoes} celular={celular} />
      </div>
    </CtxFala.Provider>
  )
}

/** Cada narração vem no `preparo` com o andamento dela, igual a um vídeo: quem pergunta é só o /estado, enquanto ela é ouvida.
 *  Aqui, uma vez por gravação que apareceu sem fala: serve para o app começar a contar dela. */
function useNarracaoOuvida() {
  const { projeto, fala, preparo, controle } = useEditor()
  const vistas = useRef(new Set<string>())
  const novas = fala ? narracoesDe(projeto).filter((i) => !i.id.startsWith('tmp-') && !preparo[i.id] && (fala[i.id]?.estado ?? 'ouvindo') === 'ouvindo').map((i) => i.id).join() : ''
  useEffect(() => {
    const l = novas ? novas.split(',').filter((id) => !vistas.current.has(id)) : []
    if (!l.length) return
    l.forEach((id) => vistas.current.add(id))
    void controle.consultar()
  }, [novas, controle])
}
