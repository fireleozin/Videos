import { useEffect, useRef, useState } from 'react'
import { Camera, Car, History, Info, Users } from 'lucide-react'
import type { Lote } from '../../../api/types'
import type { NomeVista, VistaGoPro, VistasLote } from '../../../api/tiposEditor'
import { apiEditor, urlQuadro } from '../../../api/editorApi'
import { Botao, Deslizante, Modal, Segmentado, Selecao } from '../../../components/ui'
import { useToast } from '../../../components/Toast'
import { cx, mmss } from '../../../lib/formato'
import { usePalco } from '../../../lib/tema'

/** largura do recorte 9:16 num quadro 16:9, em fração da largura, para uma altura `h` (fração da altura) */
const largura = (h: number) => h * (9 / 16) * (9 / 16)
const VISTA: Record<NomeVista, { nome: string; dica: string; icone: typeof Car }> = {
  estrada: { nome: 'Estrada', dica: 'GoPro virada para a frente: a rua, o painel.', icone: Car },
  interior: { nome: 'Interior', dica: 'GoPro virada para dentro: os bancos, o passageiro.', icone: Users },
}
// 1.7.4: canal que não é de motorista (GoPro no capacete, na bancada, no tripé…): as mesmas duas vistas, sem o carro
const VISTA_NEUTRA: typeof VISTA = {
  estrada: { nome: 'Vista da frente', dica: 'Câmera virada para a frente.', icone: Camera },
  interior: { nome: 'Vista de trás', dica: 'Câmera virada para você ou para trás.', icone: Users },
}

function EditorVista({ nome, lote, v, mudar, horizontais, motorista }: {
  nome: NomeVista
  motorista: boolean
  lote: Lote
  v: VistaGoPro | null
  mudar: (v: VistaGoPro | null) => void
  horizontais: string[]
}) {
  const info = (motorista ? VISTA : VISTA_NEUTRA)[nome]
  const palco = usePalco()
  const vids = lote.videos.filter((x) => horizontais.includes(x.id))
  const caixa = useRef<HTMLDivElement>(null)
  const [arr, setArr] = useState<null | { x0: number; base: number }>(null)
  const [tImg, setTImg] = useState(v?.tempo ?? 0)
  useEffect(() => { const t = setTimeout(() => setTImg(v?.tempo ?? 0), 250); return () => clearTimeout(t) }, [v?.tempo])
  const dur = lote.videos.find((x) => x.id === v?.video)?.duracao ?? 0
  const Ic = info.icone

  if (!v) {
    return (
      <div className="flex flex-col items-start gap-2 rounded-xl border border-dashed border-linha2 p-4">
        <span className="flex items-center gap-2 text-[14px] font-semibold text-texto"><Ic className="h-4 w-4 text-primario-claro" aria-hidden />{info.nome}</span>
        <span className="text-[13px] text-texto2">{info.dica}</span>
        <Botao tam="sm" disabled={!vids.length} onClick={() => {
          // o interior costuma estar noutro arquivo (a GoPro foi virada): sugere o 2º vídeo deitado
          const vv = (nome === 'interior' && vids[1]) || vids[0]
          mudar({ video: vv.id, tempo: Math.min(10, (vv.duracao || 20) / 2), x: 0.5 - largura(1) / 2, y: 0, w: largura(1), h: 1 })
        }}>
          Escolher o recorte da {info.nome.toLowerCase()}
        </Botao>
      </div>
    )
  }
  const pctX = (x: number) => `${x * 100}%`
  const mover = (e: React.PointerEvent) => {
    if (!arr) return
    const r = caixa.current!.getBoundingClientRect()
    const dx = (e.clientX - arr.x0) / r.width
    mudar({ ...v, x: +Math.min(Math.max(arr.base + dx, 0), 1 - v.w).toFixed(4) })
  }
  // prévia 9:16: o quadro ampliado, com a janela do recorte
  const escala = 1 / v.w
  return (
    <div className="rounded-xl border border-linha bg-painel2/40 p-3">
      <div className="mb-2 flex items-center gap-2">
        <Ic className="h-4 w-4 text-primario-claro" aria-hidden />
        <span className="text-[14px] font-semibold text-texto">{info.nome}</span>
        <span className="text-[12px] text-texto3">{info.dica}</span>
        <Botao tam="sm" variante="fantasma" className="ml-auto" onClick={() => mudar(null)}>Não usar</Botao>
      </div>
      <div className="grid grid-cols-[minmax(0,1fr)_92px] gap-3">
        <div className="min-w-0 space-y-2">
          <div ref={caixa} {...palco} className="relative aspect-video w-full touch-none select-none overflow-hidden rounded-lg bg-black"
            onPointerMove={mover} onPointerUp={() => setArr(null)} onPointerCancel={() => setArr(null)}>
            <img src={urlQuadro(lote.id, v.video, tImg)} alt="" draggable={false} className="pointer-events-none h-full w-full object-cover" />
            <div className="pointer-events-none absolute inset-0 bg-black/50" style={{ clipPath: `polygon(0 0, ${pctX(v.x)} 0, ${pctX(v.x)} 100%, 0 100%, 0 0, 100% 0, 100% 100%, ${pctX(v.x + v.w)} 100%, ${pctX(v.x + v.w)} 0, 100% 0)` }} />
            <div role="slider" tabIndex={0} aria-label={`Posição do recorte da ${info.nome.toLowerCase()}`} aria-valuemin={0} aria-valuemax={100}
              aria-valuenow={Math.round((v.x / Math.max(1 - v.w, 0.01)) * 100)}
              onKeyDown={(e) => { const d = e.key === 'ArrowRight' ? 0.02 : e.key === 'ArrowLeft' ? -0.02 : 0; if (d) { e.preventDefault(); mudar({ ...v, x: +Math.min(Math.max(v.x + d, 0), 1 - v.w).toFixed(4) }) } }}
              onPointerDown={(e) => { (e.target as HTMLElement).setPointerCapture(e.pointerId); setArr({ x0: e.clientX, base: v.x }) }}
              className="absolute cursor-ew-resize border-2 border-primario outline-none focus-visible:ring-2 focus-visible:ring-foco"
              style={{ left: pctX(v.x), top: pctX(v.y), width: pctX(v.w), height: pctX(v.h) }}
              title="Arraste para os lados" />
          </div>
          <div className={cx('grid grid-cols-1 gap-x-4 gap-y-1', v.h < 0.999 && 'sm:grid-cols-2')}>
            <Deslizante rotulo="Zoom" sufixo="%" min={100} max={200} passo={5} valor={Math.round(100 / v.h)}
              mudar={(z) => {
                const h = Math.min(1, 100 / z)
                const w = largura(h)
                const cx_ = v.x + v.w / 2
                mudar({ ...v, h: +h.toFixed(4), w: +w.toFixed(4), x: +Math.min(Math.max(cx_ - w / 2, 0), 1 - w).toFixed(4), y: +Math.min(Math.max(v.y, 0), 1 - h).toFixed(4) })
              }} />
            {v.h < 0.999 && (
              <Deslizante rotulo="Altura" sufixo="%" min={0} max={100} passo={5} valor={Math.round((v.y / Math.max(1 - v.h, 0.001)) * 100)}
                mudar={(p) => mudar({ ...v, y: +((p / 100) * (1 - v.h)).toFixed(4) })} />
            )}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {vids.length > 1 && (vids.length <= 5 ? (
              <Segmentado tam="sm" valor={v.video} mudar={(id) => mudar({ ...v, video: id, tempo: Math.min(v.tempo, lote.videos.find((x) => x.id === id)?.duracao ?? v.tempo) })}
                opcoes={vids.map((x) => ({ valor: x.id, rotulo: `Vídeo ${lote.videos.indexOf(x) + 1}` }))} />
            ) : (
              <Selecao aria-label="Vídeo de referência" value={v.video} className="w-[130px]" onChange={(e) => mudar({ ...v, video: e.target.value })}>
                {vids.map((x) => <option key={x.id} value={x.id}>Vídeo {lote.videos.indexOf(x) + 1}</option>)}
              </Selecao>
            ))}
            <label className="flex min-w-[180px] flex-1 items-center gap-2 text-[12px] text-texto2">Momento
              <input type="range" min={0} max={Math.max(dur - 0.5, 1)} step={0.5} value={v.tempo} aria-label="Momento do quadro de referência"
                onChange={(e) => mudar({ ...v, tempo: Number(e.target.value) })} className="h-6 min-w-0 flex-1 accent-primario" />
              <span className="num w-10 text-right">{mmss(v.tempo)}</span>
            </label>
          </div>
        </div>
        <div>
          <span className="mb-1 block text-center text-[12px] text-texto3">No vídeo</span>
          <div className="relative aspect-[9/16] w-full overflow-hidden rounded-lg border border-linha bg-black" aria-label="Como fica o recorte">
            <img src={urlQuadro(lote.id, v.video, tImg)} alt="" className="absolute max-w-none"
              style={{ width: `${escala * 100}%`, left: `${-v.x * escala * 100}%`, top: `${-(v.y / v.h) * 100}%`, height: `${100 / v.h}%` }} />
          </div>
        </div>
      </div>
    </div>
  )
}

/** E4: vista da GoPro por quadro de referência. Uma vez por lote, a pessoa escolhe o recorte em pé de cada vista;
 *  nas cenas sem rosto o app usa o recorte da vista parecida, no lugar do vídeo inteiro com fundo desfocado. */
export function VistasGoPro({ aberto, fechar, lote, motorista = false }: { aberto: boolean; fechar: () => void; lote: Lote; motorista?: boolean }) {
  const toast = useToast()
  const [vistas, setVistas] = useState<Partial<Record<NomeVista, VistaGoPro | null>>>({})
  const [horizontais, setHorizontais] = useState<string[] | null>(null)
  const [salvando, setSalvando] = useState(false)
  const [origem, setOrigem] = useState<VistasLote['origem']>(null)
  useEffect(() => {
    if (!aberto) return
    apiEditor.vistas(lote.id).then((d) => { setVistas(d.vistas); setHorizontais(d.videos_horizontais); setOrigem(d.origem ?? null) }).catch((e) => { toast.erro(e); setHorizontais([]) })
  }, [aberto, lote.id, toast])

  async function salvar() {
    setSalvando(true)
    try {
      await apiEditor.salvarVistas(lote.id, { estrada: vistas.estrada ?? null, interior: vistas.interior ?? null })
      toast.ok('Vistas salvas. Valem para as próximas prévias e vídeos gerados deste lote.')
      fechar()
    } catch (e) {
      toast.erro(e)
    } finally {
      setSalvando(false)
    }
  }

  return (
    <Modal aberto={aberto} fechar={fechar} largura="max-w-[980px]"
      titulo={<span className="flex items-center gap-2"><Camera className="h-4 w-4 text-primario-claro" aria-hidden />Vistas da GoPro</span>}>
      <p className="mb-3 flex items-start gap-2 text-[13px] leading-5 text-texto2">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-info" aria-hidden />
        Quando ninguém aparece na câmera, o app mostra o vídeo inteiro com fundo desfocado. Escolha aqui um recorte em pé
        para cada jeito que a GoPro fica presa: nas cenas parecidas, o app usa o seu recorte. Vale para o lote todo.
      </p>
      {origem?.de === 'ultima_vez' && !!horizontais?.length && (
        <div className="mb-3 flex flex-wrap items-center gap-x-3 gap-y-1.5 rounded-xl border border-sucesso/30 bg-sucesso/[0.06] px-3.5 py-2.5 text-[13px] leading-5">
          <History className="h-4 w-4 shrink-0 text-sucesso" aria-hidden />
          <span className="min-w-0 flex-1 text-texto">Usando as vistas da última vez{origem.camera ? ` (mesma câmera: ${origem.camera})` : ''}. Se a GoPro mudou de lugar{motorista ? ' no carro' : ''}, ajuste e salve.</span>
          <Botao tam="sm" variante="fantasma" onClick={() => { setVistas({}); setOrigem(null) }}>Escolher do zero</Botao>
        </div>
      )}
      {horizontais === null ? <p className="text-[13px] text-texto3">Carregando…</p> : !horizontais.length ? (
        <p className="rounded-xl border border-linha px-3 py-5 text-center text-[13px] text-texto2">Este lote não tem vídeo deitado (da GoPro). As vistas servem só para eles.</p>
      ) : (
        <div className={cx('grid gap-3', 'grid-cols-1 lg:grid-cols-2')}>
          {(['estrada', 'interior'] as NomeVista[]).map((n) => (
            <EditorVista key={n} nome={n} motorista={motorista} lote={lote} v={vistas[n] ?? null} horizontais={horizontais}
              mudar={(v) => setVistas((x) => ({ ...x, [n]: v }))} />
          ))}
        </div>
      )}
      <div className="mt-4 flex justify-end gap-2">
        <Botao variante="fantasma" onClick={fechar}>Cancelar</Botao>
        <Botao variante="primario" carregando={salvando} disabled={!horizontais?.length} onClick={salvar}>Salvar as vistas</Botao>
      </div>
    </Modal>
  )
}
