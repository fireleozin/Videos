// Página de teste do player ao vivo (não entra no app): dois <video> da base, a legenda por cima e os controles expostos
// em window.prova para o Playwright. Quem roda: testes/player.mjs.
import { StrictMode, useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import '../src/index.css'
import { AssAoVivo, type ControleAss } from '../src/components/AssAoVivo'
import { usePlayerBase, type PedacoBase } from '../src/lib/playerBase'

interface Montagem { pedacos: PedacoBase[]; ass: string; fontes: string[]; largura: number; altura: number }

const VAZIO: Montagem = { pedacos: [], ass: '', fontes: [], largura: 270, altura: 480 }
const avisos: string[] = []

function Palco() {
  const [m, setM] = useState<Montagem>(VAZIO)
  const legenda = useRef<ControleAss>(null)
  const p = usePlayerBase(m.pedacos)
  const estado = useRef(p)
  estado.current = p
  useEffect(() => {
    window.prova = {
      montar: (x) => setM((antes) => ({ ...antes, ...x })),
      ir: p.ir, tocar: p.tocar, pausar: p.pausar,
      estado: () => {
        const e = estado.current
        return {
          tempo: e.player.current?.tempo ?? -1, montado: e.player.current?.montado ?? -1, tempoTela: e.tempo, duracao: e.duracao, tocando: e.tocando, esperando: e.esperando,
          ativo: e.ativo, erro: e.erro, emendas: [...(e.player.current?.emendas ?? [])], desenhoMs: legenda.current?.ultimoMs() ?? 0,
          videos: [...document.querySelectorAll('video')].map((v) => ({ t: v.currentTime, parado: v.paused, mudo: v.muted, taxa: v.playbackRate, z: v.style.zIndex })),
        }
      },
      avisos,
    }
    document.title = 'pronta'
  }, [p.ir, p.tocar, p.pausar])
  const video = { position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'fill' } as const
  return (
    <div id="palco" style={{ position: 'relative', width: m.largura, height: m.altura, overflow: 'hidden', background: '#000' }}>
      <video ref={p.refA} style={video} />
      <video ref={p.refB} style={video} />
      {m.ass && (
        <AssAoVivo ref={legenda} ass={m.ass} tempo={p.montado} largura={m.largura} altura={m.altura} fontes={m.fontes} aoQuadro={p.aoQuadro}
          aoAbrir={() => avisos.push('abriu')} aoFalhar={(motivo) => avisos.push('falhou: ' + motivo)} />
      )}
    </div>
  )
}

export interface Prova {
  montar: (x: Partial<Montagem>) => void
  ir: (t: number) => void
  tocar: () => void
  pausar: () => void
  estado: () => { tempo: number; montado: number; tempoTela: number; duracao: number; tocando: boolean; esperando: boolean; ativo: number; erro: string | null
    emendas: number[]; desenhoMs: number; videos: { t: number; parado: boolean; mudo: boolean; taxa: number; z: string }[] }
  avisos: string[]
}
declare global { interface Window { prova: Prova } }

createRoot(document.getElementById('raiz')!).render(<StrictMode><Palco /></StrictMode>)
