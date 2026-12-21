import React, { useCallback, useMemo, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { flushSync } from 'react-dom'
import { Timeline, type TimelineState } from '@xzdarcy/react-timeline-editor'
import '@xzdarcy/react-timeline-editor/dist/react-timeline-editor.css'
import { gerar, type Item } from './dados'
import { criarRelogio } from './relogio'
import { LinhaFaixas } from './LinhaFaixas'

const q = new URLSearchParams(location.search)
const modo = q.get('modo') ?? 'nossa'
const nPal = Number(q.get('palavras') ?? 600)
const nItens = Number(q.get('itens') ?? 60)
const D = gerar(nPal, nItens)
const relogio = criarRelogio()
const w = window as any
w.__renders = 0
w.relogio = relogio
const marca = performance.now()

function Nossa() {
  const [itens, setItens] = useState(D.itens)
  const [pxs, setPxs] = useState(40)
  w.zoom = (z: number) => flushSync(() => setPxs(z))
  w.tique = (t: number) => relogio.ir(t)
  w.rolar = (x: number) => { document.querySelector<HTMLElement>('[data-rolagem]')!.scrollLeft = x }
  const mudar = useCallback((id: string, ini: number, fim: number) => setItens((l) => l.map((i) => (i.id === id ? { ...i, ini, fim } : i))), [])
  w.itens = itens
  return <LinhaFaixas itens={itens} palavras={D.palavras} dur={D.dur} pxs={pxs} relogio={relogio} mudar={mudar} />
}

function Lib({ comPalavras }: { comPalavras: boolean }) {
  const ref = useRef<TimelineState>(null)
  const [pxs, setPxs] = useState(40)
  const ini = useMemo(() => {
    const faixas = ['video', 'legenda', 'texto', 'efeito', 'midia', 'musica']
    return faixas.map((f) => ({
      id: f,
      actions: f === 'legenda'
        ? (comPalavras ? D.palavras.map((p, i) => ({ id: `p${i}`, start: p.ini, end: p.fim, effectId: 'x', rotulo: p.w })) : [])
        : D.itens.filter((i: Item) => i.faixa === f).map((i) => ({ id: i.id, start: i.ini, end: i.fim, effectId: 'x', rotulo: i.rotulo })),
    }))
  }, [])
  const [dados, setDados] = useState(ini)
  w.zoom = (z: number) => flushSync(() => setPxs(z))
  w.tique = (t: number) => ref.current!.setTime(t)
  w.rolar = (x: number) => ref.current!.setScrollLeft(x)
  w.itens = dados
  return (
    <Timeline ref={ref} editorData={dados as any} effects={{ x: { id: 'x' } } as any} scale={5} scaleWidth={pxs * 5} startLeft={20} rowHeight={28}
      dragLine autoScroll onChange={(d: any) => setDados(d)} style={{ width: '100%', height: 260 }} minScaleCount={120} maxScaleCount={130}
      getActionRender={(a: any) => { w.__renders++; return <span data-id={a.id} style={{ fontSize: 11 }}>{a.rotulo}</span> }} />
  )
}

const App = modo === 'nossa' ? <Nossa /> : <Lib comPalavras={modo === 'lib'} />
const raiz = createRoot(document.getElementById('root')!)
flushSync(() => raiz.render(App))
requestAnimationFrame(() => requestAnimationFrame(() => { w.__montou = performance.now() - marca }))
