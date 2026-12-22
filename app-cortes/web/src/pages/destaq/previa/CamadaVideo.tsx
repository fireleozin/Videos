// A imagem: os dois <video>, a miniatura quando ainda não há vídeo, e os efeitos aproximados por cima.
import { memo, useEffect, useMemo, useRef } from 'react'
import { useEditor } from '../editor'
import { fonteEm } from './pedacos.ts'
import { MEIO, lugarDaFilmagem, livreDe, parteEm, recorteEm, recorteLivre } from './recorte.ts'
import { ANCORA_Y, CONTINUA } from '../../../lib/destaq/efeitosNumeros.ts'
import { CamadaDesfoque } from './CamadaDesfoque'
import { efeitosDoProjeto, quadroEm } from './efeitos.ts'
import type { PlayerEditor } from './usePlayer'

export const CamadaVideo = memo(function CamadaVideo({ p, continuaNoAss }: { p: PlayerEditor; continuaNoAss: boolean }) {
  const { edl, projeto, preparo } = useEditor()
  const camera = useRef<HTMLDivElement>(null), congelada = useRef<HTMLCanvasElement>(null), tira = useRef<HTMLDivElement>(null)
  const luz = useRef<HTMLDivElement>(null), raiva = useRef<HTMLDivElement>(null), continua = useRef<HTMLDivElement>(null)
  const efeitos = useMemo(() => efeitosDoProjeto(edl, projeto.itens), [edl, projeto.itens])
  const x = useRef({ efeitos, preparo, vertical: true, continuaNoAss, projeto, fontes: p.fontes })
  x.current = { efeitos, preparo, vertical: projeto.formato === 'vertical', continuaNoAss, projeto, fontes: p.fontes }
  const { player, aoQuadro } = p

  const pintar = useRef((_t: number, _m: number) => {})
  useEffect(() => {
    let segura: string | null = null, transformado = '', filtrado = '', luzAntes = 0, raivaAntes = 0, tiraAntes = '', semImagem = true, contAntes = '', ancoraAntes = `0.5 ${ANCORA_Y}`
    const lugares = new WeakMap<HTMLVideoElement, string>()
    const quadro = (_t: number, m: number) => {
      const pl = player.current, cam = camera.current
      if (!pl || !cam) return
      const e = quadroEm(x.current.efeitos, m)
      const tr = e.escala === 1 && !e.x && !e.y ? '' : `translate(${e.x.toFixed(2)}cqmin, ${e.y.toFixed(2)}cqmin) scale(${e.escala.toFixed(4)})`
      if (tr !== transformado) { transformado = tr; cam.style.transform = tr }
      const anc = `${e.ancoraX} ${e.ancora}`
      if (anc !== ancoraAntes) { ancoraAntes = anc; cam.style.transformOrigin = `${e.ancoraX * 100}% ${e.ancora * 100}%` }
      // o original ainda não foi recortado: a imagem movida à mão mostra aqui o mesmo recorte do vídeo pronto. (No meio de um
      // salto, o arquivo da frente ainda é o de antes: não mexe nele.)
      const at = pl.atual, livre = at ? livreDe(parteEm(x.current.projeto, at.origem, pl.origem)) : null, vdo = pl.videoAtivo
      const cru = !!at && fonteEm(x.current.fontes[at.origem], pl.origem)?.fonte === 'original'
      const rec = livre && cru ? recorteEm(x.current.projeto, at!.origem, pl.origem) : null, lug = rec ? JSON.stringify(rec) : ''
      if (at?.url && vdo.getAttribute('src') === at.url && (lugares.get(vdo) ?? '') !== lug) {
        lugares.set(vdo, lug)
        Object.assign(vdo.style, rec ? { inset: 'auto', ...lugarDaFilmagem(rec) } : { inset: '', left: '', top: '', width: '', height: '' })
      }
      if (e.filtro !== filtrado) { filtrado = e.filtro; cam.style.filter = e.filtro }
      const claro = Math.round(e.clarao * 100) / 100
      if (claro !== luzAntes) { luzAntes = claro; const s = luz.current!.style; s.background = claro > 0 ? '#fff' : '#000'; s.opacity = String(Math.abs(claro)) }
      const v = Math.round(e.vermelho * 100) / 100
      if (v !== raivaAntes) { raivaAntes = v; raiva.current!.style.opacity = String(v) }
      const cont = e.continua && !x.current.continuaNoAss ? e.continua : null, chaveCont = cont ? `${cont.texto}|${cont.falta.toFixed(3)}` : ''
      if (chaveCont !== contAntes) {
        contAntes = chaveCont
        const el = continua.current!, s = el.style, l = CONTINUA[x.current.vertical ? 'vertical' : 'horizontal']
        s.display = cont ? '' : 'none'
        if (cont) {
          if (el.textContent !== cont.texto) el.textContent = cont.texto
          s.top = `${l.y * 100}%`; s.width = `${l.larg * 100}%`
          s.left = `${(l.x + (1 - l.x) * cont.falta) * 100}%`
          s.fontSize = `${Math.min(l.larg * 14, (l.larg * 175) / cont.texto.length).toFixed(2)}cqw`
        }
      }
      // congelar sem pôr tempo a mais: o vídeo (e o som) seguem por baixo e uma foto do quadro fica por cima
      const c = congelada.current!
      if (e.segura !== segura) {
        segura = e.segura
        const vd = pl.videoAtivo
        const tem = !!segura && pl.imagem && vd.videoWidth > 0
        if (tem) {
          const r = c.getBoundingClientRect(), a = c.offsetWidth / Math.max(1, c.offsetHeight) || r.width / r.height
          const w = rec ? rec.w * vd.videoWidth : Math.min(vd.videoWidth, vd.videoHeight * a), h = rec ? rec.h * vd.videoHeight : w / a
          const [cx, cy] = rec ? [rec.x * vd.videoWidth, rec.y * vd.videoHeight] : [(vd.videoWidth - w) / 2, (vd.videoHeight - h) / 2]
          c.width = Math.round(w); c.height = Math.round(h)
          c.getContext('2d')!.drawImage(vd, cx, cy, w, h, 0, 0, w, h)
        }
        c.style.display = tem ? '' : 'none'
      }
      // sem vídeo: a miniatura mais perto
      const sem = !pl.imagem
      if (sem !== semImagem) { semImagem = sem; tira.current!.style.display = sem ? '' : 'none' }
      if (sem) {
        const q = pl.atual, t = q && x.current.preparo[q.origem]?.tira
        const i = t ? Math.min(t.n - 1, Math.max(0, Math.floor(pl.origem / t.passo_s))) : 0
        const chave = t ? `${q.origem}:${i}:${x.current.vertical}:${livre ? Object.values(livre).join() : ''}` : ''
        if (chave !== tiraAntes) {
          tiraAntes = chave
          const d = tira.current!.firstElementChild as HTMLElement
          if (!t) d.style.backgroundImage = 'none'
          else {
            Object.assign(d.style, lugarDaFilmagem(recorteLivre(t, x.current.vertical, livre ?? MEIO)))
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
  useEffect(() => { const pl = player.current; if (pl) pintar.current(pl.tempo, pl.montado) }, [efeitos, preparo, projeto.enquadramento, p.fontes, player])

  return (
    <>
      <div ref={camera} className="dc-camera">
        <video ref={p.refA} playsInline tabIndex={-1} aria-hidden />
        <video ref={p.refB} playsInline tabIndex={-1} aria-hidden />
        <div ref={tira} className="dc-tira"><div /></div>
        <canvas ref={congelada} className="dc-camada z-[4] h-full w-full" style={{ display: 'none' }} />
        <CamadaDesfoque p={p} />
      </div>
      <div ref={raiva} className="dc-camada z-[1]" style={{ opacity: 0, mixBlendMode: 'multiply', background: 'radial-gradient(circle, rgb(255 76 98) 45%, rgb(130 25 38))' }} />
      <div ref={luz} className="dc-camada z-[1]" style={{ opacity: 0 }} />
      <div className="dc-camada z-[1]"><div ref={continua} className="dc-continua" style={{ display: 'none' }}>To be continued</div></div>
    </>
  )
})
