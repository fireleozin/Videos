// "Mover a imagem": a filmagem inteira, parada, com o recorte por cima. A pessoa arrasta o recorte e aproxima com a roda do
// mouse, dois dedos ou a barra. Vale no pedaço escolhido; as cópias dele mostram a mesma imagem.
import { useCallback, useEffect, useRef, useState } from 'react'
import { Check, RotateCcw, X } from 'lucide-react'
import type { Trecho } from '../../../api/tiposDestaq'
import { useToast } from '../../../components/Toast'
import { Botao, BotaoIcone, Deslizante } from '../../../components/ui'
import { janelaFinal } from '../../../lib/destaq/edl.ts'
import { useEditor } from '../editor'
import { BarraMarcar } from './BarraMarcar'
import { TECLAS, prender, useTeclasPresas } from './presa'
import { ESCALA_MAX, MEIO, centroDe, formatoDaFilmagem, livreDe, parteEm, recorteLivre } from './recorte.ts'
import type { Livre } from './recorte.ts'

/** Quem pede dispara 'destaq:mover-imagem' (`detail.id` = o pedaço; sem ele, o escolhido ou o da agulha). */
export function useMover() {
  const ed = useEditor()
  const toast = useToast()
  const [trecho, setTrecho] = useState<string | null>(null)
  const agora = useRef(ed)
  agora.current = ed
  useEffect(() => {
    const f = (e: Event) => {
      const x = agora.current, { relogio, projeto, edl } = x
      relogio.pausar()
      if (x.momento) x.fecharMomento()
      const a = x.agulha(), t = projeto.trechos.find((q) => q.id === ((e as CustomEvent<{ id?: string } | null>).detail?.id ?? x.trechoEscolhido?.id ?? a?.trecho))
      const j = t && janelaFinal(edl, { ...t, trecho: t.id })
      if (!t || !j) { toast.erro('Não há vídeo neste ponto. Vá até a parte que você quer mudar.'); return }
      // a imagem parada é a da agulha; se ela está em outro pedaço, vai para este
      if (a?.trecho !== t.id) relogio.ir(Math.min(j[0] + 0.1, (j[0] + j[1]) / 2))
      setTrecho(t.id)
    }
    window.addEventListener('destaq:mover-imagem', f)
    return () => window.removeEventListener('destaq:mover-imagem', f)
  }, [toast])
  const fechar = useCallback(() => setTrecho(null), [])
  const t = ed.projeto.trechos.find((x) => x.id === trecho) ?? null
  return { t, fechar }
}

/** A filmagem no instante `s`: a miniatura já, o quadro de verdade assim que o arquivo abre. */
function Quadro({ video, s, ruins }: { video: string; s: number; ruins: ReadonlyMap<string, boolean> }) {
  const { preparo } = useEditor()
  // ao sair, solta o arquivo da filmagem (4K aberto pesa)
  const antes = useRef<HTMLVideoElement | null>(null)
  const ref = useCallback((el: HTMLVideoElement | null) => { if (!el && antes.current) { antes.current.removeAttribute('src'); antes.current.load() } antes.current = el }, [])
  const [tem, setTem] = useState(false)
  const t = preparo[video]?.tira, url = preparo[video]?.original?.url
  const col = t ? Math.min(t.colunas || t.n, t.n) : 1, i = t ? prender(Math.floor(s / t.passo_s), 0, t.n - 1) : 0, lin = t ? Math.ceil(t.n / col) : 1
  const em = (k: number, de: number) => (de > 1 ? (k / (de - 1)) * 100 : 0)
  return (
    <>
      {t && <div className="absolute inset-0" style={{ backgroundImage: `url("${t.url}")`, backgroundSize: `${col * 100}% ${lin * 100}%`, backgroundPosition: `${em(i % col, col)}% ${em(Math.floor(i / col), lin)}%` }} />}
      {url && !ruins.has(url) && <video ref={ref} src={url} muted playsInline preload="auto" tabIndex={-1} aria-hidden data-quadro={tem || undefined} className="absolute inset-0 h-full w-full object-fill" style={{ opacity: tem ? 1 : 0 }}
        onLoadedMetadata={(e) => { e.currentTarget.currentTime = Math.min(s, Math.max(0, e.currentTarget.duration - 0.05)) }} onSeeked={(e) => setTem(e.currentTarget.videoWidth > 0)} />}
    </>
  )
}

export function MoverImagem({ t, fechar, barra, ruins }: { t: Trecho; fechar: () => void; barra: HTMLElement | null; ruins: ReadonlyMap<string, boolean> }) {
  const { projeto, mandar, agulha, largura } = useEditor()
  const v = projeto.videos.find((x) => x.id === t.video), vertical = projeto.formato === 'vertical', ar = formatoDaFilmagem(v) || (vertical ? 9 / 16 : 16 / 9)
  const [s] = useState(() => { const a = agulha(); return a && a.trecho === t.id ? a.s : t.inicio })
  const [antes] = useState(() => livreDe(parteEm(projeto, t.video, s)))
  const [l, setL] = useState<Livre>(() => centroDe(v, vertical, antes ?? MEIO))
  const r = recorteLivre(v, vertical, l), inteira = r.w > 0.999 && r.h > 0.999
  const palco = useRef<HTMLDivElement>(null), filme = useRef<HTMLDivElement>(null), caixa = useRef<HTMLDivElement>(null)
  useTeclasPresas(palco, caixa, fechar)
  const por = useCallback((f: (x: Livre) => Livre) => setL((x) => centroDe(v, vertical, f(x))), [v, vertical])
  const aproximar = useCallback((k: number) => por((x) => ({ ...x, escala: prender(x.escala * k, 1, ESCALA_MAX) })), [por])

  useEffect(() => {
    const el = palco.current!
    // a roda também rola a página: aqui ela é só do recorte
    const roda = (e: WheelEvent) => { e.preventDefault(); aproximar(Math.exp(-prender(e.deltaMode ? e.deltaY * 30 : e.deltaY, -240, 240) * 0.0015)) }
    el.addEventListener('wheel', roda, { passive: false })
    return () => el.removeEventListener('wheel', roda)
  }, [aproximar])

  // um dedo leva; dois aproximam e levam juntos
  const dedos = useRef(new Map<number, { x: number; y: number }>())
  const meio = () => { const p = [...dedos.current.values()], x = p.reduce((a, q) => a + q.x, 0) / p.length, y = p.reduce((a, q) => a + q.y, 0) / p.length; return { x, y, vao: p.length > 1 ? Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y) : 0 } }
  const mexeu = (e: React.PointerEvent) => {
    if (!dedos.current.has(e.pointerId)) return
    const a = meio()
    dedos.current.set(e.pointerId, { x: e.clientX, y: e.clientY })
    const b = meio(), q = filme.current!.getBoundingClientRect(), k = a.vao > 8 && b.vao > 8 ? b.vao / a.vao : 1
    // afastar os dedos aproxima, como em qualquer foto
    por((x) => ({ x_pct: x.x_pct + ((b.x - a.x) / q.width) * 100, y_pct: x.y_pct + ((b.y - a.y) / q.height) * 100, escala: prender(x.escala * k, 1, ESCALA_MAX) }))
  }
  const soltou = (e: React.PointerEvent) => { dedos.current.delete(e.pointerId) }

  const intervalo = { op: 'enquadramento.definir' as const, video: t.video, inicio: t.inicio, fim: t.fim }
  const pronto = () => {
    if (!antes || JSON.stringify(centroDe(v, vertical, antes)) !== JSON.stringify(l)) mandar([{ ...intervalo, modo: 'livre', ...l }])
    fechar()
  }
  const aMao = !!projeto.enquadramento[t.video]?.partes?.some((q) => q.modo === 'livre' && q.fim > t.inicio + 0.01 && q.inicio < t.fim - 0.01)
  const automatico = () => {
    if (aMao) mandar([{ ...intervalo, modo: projeto.enquadramento[t.video]?.modo ?? 'auto' }])
    fechar()
  }
  const teclas = (e: React.KeyboardEvent) => {
    e.stopPropagation()
    const p = e.shiftKey ? 5 : 1, d = TECLAS[e.key]
    if (e.key === 'Enter') pronto()
    else if (d) por((x) => ({ ...x, x_pct: x.x_pct + d[0] * p, y_pct: x.y_pct + d[1] * p }))
    else if (['+', '=', '-'].includes(e.key)) aproximar(e.key === '-' ? 1 / 1.1 : 1.1)
    else return
    e.preventDefault()
  }
  const semFoco = (e: React.MouseEvent) => e.preventDefault()
  return (
    <>
      <div ref={palco} className="dc-mover" data-mover={t.id} onClick={(e) => e.stopPropagation()}
        onPointerDown={(e) => { if (e.button !== 0) return; e.preventDefault(); caixa.current?.focus({ preventScroll: true }); e.currentTarget.setPointerCapture(e.pointerId); dedos.current.set(e.pointerId, { x: e.clientX, y: e.clientY }) }}
        onPointerMove={mexeu} onPointerUp={soltou} onPointerCancel={soltou}>
        <div ref={filme} className="dc-filme" style={{ ['--dc-filme' as string]: ar }}>
          <Quadro video={t.video} s={s} ruins={ruins} />
          <div ref={caixa} className="dc-recorte" data-recorte tabIndex={0} role="group" onKeyDown={teclas}
            aria-label="Parte da filmagem que aparece no vídeo. As setas mudam de lugar, mais e menos aproximam, Enter guarda, Esc desiste"
            style={{ left: `${r.x * 100}%`, top: `${r.y * 100}%`, width: `${r.w * 100}%`, height: `${r.h * 100}%` }} />
        </div>
      </div>
      <BarraMarcar onde={barra} frase={inteira ? 'A imagem já aparece inteira. Aproxime para poder mover.' : `Arraste a parte que vai aparecer neste pedaço. ${largura === 'celular' ? 'Aproxime com dois dedos.' : 'Aproxime com a roda do mouse.'}`}
        meio={<div className="w-full min-w-[150px]"><Deslizante rotulo="Aproximar" valor={Math.round(l.escala * 100)} min={100} max={ESCALA_MAX * 100} passo={5} mudar={(x) => por((y) => ({ ...y, escala: x / 100 }))} /></div>}>
        <BotaoIcone icone={X} rotulo="Fechar sem mudar" className="border border-linha/70 max-[999px]:!h-11 max-[999px]:!w-11" onMouseDown={semFoco} onClick={fechar} />
        <Botao tam="sm" icone={RotateCcw} onMouseDown={semFoco} onClick={automatico}>Voltar ao automático</Botao>
        <Botao tam="sm" variante="primario" icone={Check} onMouseDown={semFoco} onClick={pronto}>Pronto</Botao>
      </BarraMarcar>
    </>
  )
}
