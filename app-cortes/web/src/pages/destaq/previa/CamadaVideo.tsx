// A imagem: os dois <video>, a miniatura quando ainda não há vídeo, e os efeitos aproximados por cima.
import { memo, useEffect, useMemo, useRef } from 'react'
import { useEditor } from '../editor'
import { efeitosDoProjeto, quadroEm } from './efeitos.ts'
import type { PlayerEditor } from './usePlayer'

export const CamadaVideo = memo(function CamadaVideo({ p, continuaNoAss }: { p: PlayerEditor; continuaNoAss: boolean }) {
  const { edl, projeto, preparo } = useEditor()
  const camera = useRef<HTMLDivElement>(null), congelada = useRef<HTMLCanvasElement>(null), tira = useRef<HTMLDivElement>(null)
  const luz = useRef<HTMLDivElement>(null), raiva = useRef<HTMLDivElement>(null), continua = useRef<HTMLDivElement>(null)
  const efeitos = useMemo(() => efeitosDoProjeto(edl, projeto.itens), [edl, projeto.itens])
  const x = useRef({ efeitos, preparo, vertical: true, continuaNoAss })
  x.current = { efeitos, preparo, vertical: projeto.formato === 'vertical', continuaNoAss }
  const { player, aoQuadro } = p

  const pintar = useRef((_t: number, _m: number) => {})
  useEffect(() => {
    let segura: string | null = null, transformado = '', filtrado = '', luzAntes = 0, raivaAntes = 0, tiraAntes = '', semImagem = true, contAntes = false
    const quadro = (_t: number, m: number) => {
      const pl = player.current, cam = camera.current
      if (!pl || !cam) return
      const e = quadroEm(x.current.efeitos, m)
      const tr = e.escala === 1 && !e.x && !e.y ? '' : `translate(${e.x.toFixed(2)}cqw, ${e.y.toFixed(2)}cqw) scale(${e.escala.toFixed(4)})`
      if (tr !== transformado) { transformado = tr; cam.style.transform = tr }
      if (e.filtro !== filtrado) { filtrado = e.filtro; cam.style.filter = e.filtro }
      const claro = Math.round(e.clarao * 100) / 100
      if (claro !== luzAntes) { luzAntes = claro; const s = luz.current!.style; s.background = claro > 0 ? '#fff' : '#000'; s.opacity = String(Math.abs(claro)) }
      const v = Math.round(e.vermelho * 100) / 100
      if (v !== raivaAntes) { raivaAntes = v; raiva.current!.style.opacity = String(v) }
      const cont = e.continua && !x.current.continuaNoAss
      if (cont !== contAntes) { contAntes = cont; continua.current!.style.display = cont ? '' : 'none' }
      // congelar sem pôr tempo a mais: o vídeo (e o som) seguem por baixo e uma foto do quadro fica por cima
      const c = congelada.current!
      if (e.segura !== segura) {
        segura = e.segura
        const vd = pl.videoAtivo
        const tem = !!segura && pl.imagem && vd.videoWidth > 0
        if (tem) {
          const r = c.getBoundingClientRect(), a = c.offsetWidth / Math.max(1, c.offsetHeight) || r.width / r.height
          const w = Math.min(vd.videoWidth, vd.videoHeight * a), h = w / a
          c.width = Math.round(w); c.height = Math.round(h)
          c.getContext('2d')!.drawImage(vd, (vd.videoWidth - w) / 2, (vd.videoHeight - h) / 2, w, h, 0, 0, w, h)
        }
        c.style.display = tem ? '' : 'none'
      }
      // sem vídeo: a miniatura mais perto
      const sem = !pl.imagem
      if (sem !== semImagem) { semImagem = sem; tira.current!.style.display = sem ? '' : 'none' }
      if (sem) {
        const q = pl.atual, t = q && x.current.preparo[q.origem]?.tira
        const i = t ? Math.min(t.n - 1, Math.max(0, Math.floor(pl.origem / t.passo_s))) : 0
        const chave = t ? `${q.origem}:${i}:${x.current.vertical}` : ''
        if (chave !== tiraAntes) {
          tiraAntes = chave
          const d = tira.current!.firstElementChild as HTMLElement
          if (!t) d.style.backgroundImage = 'none'
          else {
            const ar = t.w / t.h, tela = x.current.vertical ? 9 / 16 : 16 / 9
            d.style.width = `${Math.max(100, (100 * ar) / tela)}%`
            d.style.height = `${Math.max(100, (100 * tela) / ar)}%`
            d.style.backgroundImage = `url("${t.url}")`
            const col = Math.min(t.colunas || t.n, t.n), lin = Math.ceil(t.n / col), em = (k: number, de: number) => (de > 1 ? (k / (de - 1)) * 100 : 0)
            d.style.backgroundSize = `${col * 100}% ${lin * 100}%`
            d.style.backgroundPosition = `${em(i % col, col)}% ${em(Math.floor(i / col), lin)}%`
          }
        }
      }
    }
    pintar.current = quadro
    return aoQuadro(quadro)
  }, [aoQuadro, player])
  // mudou um efeito com o player parado
  useEffect(() => { const pl = player.current; if (pl) pintar.current(pl.tempo, pl.montado) }, [efeitos, preparo, player])

  return (
    <>
      <div ref={camera} className="dc-camera">
        <video ref={p.refA} playsInline tabIndex={-1} aria-hidden />
        <video ref={p.refB} playsInline tabIndex={-1} aria-hidden />
        <div ref={tira} className="dc-tira"><div /></div>
        <canvas ref={congelada} className="dc-camada z-[4] h-full w-full" style={{ display: 'none' }} />
      </div>
      <div ref={raiva} className="dc-camada z-[1]" style={{ opacity: 0, background: 'radial-gradient(circle, rgb(230 20 10 / .45), rgb(190 0 0 / .95))' }} />
      <div ref={luz} className="dc-camada z-[1]" style={{ opacity: 0 }} />
      <div ref={continua} className="dc-camada z-[1]" style={{ display: 'none' }}><span className="dc-continua">To be continued</span></div>
    </>
  )
})
