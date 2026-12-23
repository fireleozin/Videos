import { useEffect, useRef, useState } from 'react'
import { Car, Check, Loader2, ScanSearch, ShieldAlert, ShieldCheck, SquareDashedMousePointer, Trash2, X } from 'lucide-react'
import type { Corte, VideoLote } from '../../../api/types'
import type { AreaDesfoque, EstadoPlacasIA, MotivoDesfoque, PlacaAchada, ProcuraPlacas } from '../../../api/tiposEditor'
import { apiEditor, urlQuadro } from '../../../api/editorApi'
import { ErroApi } from '../../../api/client'
import { Botao, BotaoIcone, Interruptor, Segmentado, Selecao } from '../../../components/ui'
import { useToast } from '../../../components/Toast'
import { cx, mmss } from '../../../lib/formato'
import { usePalco } from '../../../lib/tema'
import { placasDoCorte, textoPlacas } from '../../../lib/placas'
import type { PadraoPlacas } from '../../../lib/placas'
import { blocos, novoId, paraCorte, paraOrigem } from './tempoCorte'

export const MOTIVOS: { valor: MotivoDesfoque; rotulo: string }[] = [
  { valor: 'tela_app', rotulo: 'Tela do app' },
  { valor: 'placa', rotulo: 'Placa' },
  { valor: 'rosto', rotulo: 'Rosto sem autorização' },
  { valor: 'outro', rotulo: 'Outra coisa' },
]

type Caixa = { x: number; y: number; w: number; h: number }
const limitar = (v: number) => Math.min(Math.max(v, 0), 1)

/** A área vale neste momento? (sem início/fim = o corte todo) */
const ativaEm = (a: AreaDesfoque, video: string, s: number) => a.video === video && a.ligado !== false
  && (a.inicio == null || a.fim == null || (s >= a.inicio - 0.05 && s <= a.fim + 0.05))

/** H5 + P14: desenhar retângulos para borrar (tela do app, placa, rosto sem autorização), placas achadas sozinhas
 *  para conferir e o lembrete "passageiro autorizou?". */
export function DesfoqueCorte({ c, loteId, videos, tempo, ir, mudar, placasLote, motorista = false }: {
  c: Corte
  /** o que vale para as placas neste lote; vale quando o corte não escolheu */
  placasLote?: PadraoPlacas
  /** 1.7.2: passageiro e cena encenada só no canal Motorista de app */
  motorista?: boolean
  loteId: string
  videos: VideoLote[]
  tempo: number
  ir: (tc: number) => void
  mudar: (fn: (c: Corte) => void) => void
}) {
  const toast = useToast()
  const palco = usePalco()
  const bs = blocos(c.trechos)
  const o = paraOrigem(bs, tempo)
  const [sel, setSel] = useState<string | null>(null)
  const [novo, setNovo] = useState<null | { x0: number; y0: number; caixa: Caixa }>(null)
  const [mov, setMov] = useState<null | { id: string; modo: 'mover' | 'canto'; x0: number; y0: number; caixa: Caixa; base: Caixa }>(null)
  const [placas, setPlacas] = useState<PlacaAchada[] | null>(null)
  const [procurando, setProcurando] = useState(false)
  const [ia, setIa] = useState<EstadoPlacasIA | null>(null)
  useEffect(() => { apiEditor.placasIA().then(setIa).catch(() => setIa(null)) }, [])
  const minutos = c.trechos.reduce((s, t) => s + t.fim - t.inicio, 0) / 60
  const quadro = useRef<HTMLDivElement>(null)
  // o quadro muda a cada 0,5 s de diferença (o servidor guarda no cache)
  const tQuadro = o ? Math.round(o.s * 2) / 2 : 0
  const areas = c.desfoques ?? []
  const visiveis = o ? areas.filter((a) => ativaEm(a, o.video, o.s)) : []
  // o quadro tem a forma do vídeo (as caixas são frações dele)
  const vertical = !!videos.find((v) => v.id === o?.video)?.vertical

  function ponto(e: React.PointerEvent) {
    const r = quadro.current!.getBoundingClientRect()
    return { x: limitar((e.clientX - r.left) / r.width), y: limitar((e.clientY - r.top) / r.height) }
  }
  function baixar(e: React.PointerEvent) {
    if (!o || e.button !== 0) return
    ;(e.target as HTMLElement).setPointerCapture(e.pointerId)
    const p = ponto(e)
    setSel(null)
    setNovo({ x0: p.x, y0: p.y, caixa: { x: p.x, y: p.y, w: 0, h: 0 } })
  }
  function mover(e: React.PointerEvent) {
    const p = ponto(e)
    if (novo) setNovo({ ...novo, caixa: { x: Math.min(novo.x0, p.x), y: Math.min(novo.y0, p.y), w: Math.abs(p.x - novo.x0), h: Math.abs(p.y - novo.y0) } })
    if (mov) {
      const dx = p.x - mov.x0
      const dy = p.y - mov.y0
      const b = mov.base
      setMov({ ...mov, caixa: mov.modo === 'mover'
        ? { ...b, x: limitar(Math.min(b.x + dx, 1 - b.w)), y: limitar(Math.min(b.y + dy, 1 - b.h)) }
        : { ...b, w: Math.max(0.02, Math.min(b.w + dx, 1 - b.x)), h: Math.max(0.02, Math.min(b.h + dy, 1 - b.y)) } })
    }
  }
  function soltar() {
    if (novo && o) {
      const cx_ = novo.caixa
      setNovo(null)
      if (cx_.w >= 0.02 && cx_.h >= 0.02) {
        const id = novoId(c.desfoques, 'd')
        mudar((x) => { x.desfoques = [...(x.desfoques ?? []), { id, video: o.video, ...arred(cx_), motivo: 'tela_app' }] })
        setSel(id)
      }
    }
    if (mov) {
      const m = mov
      setMov(null)
      mudar((x) => { const a = x.desfoques?.find((d) => d.id === m.id); if (a) Object.assign(a, arred(m.caixa)) })
    }
  }
  const arred = (k: Caixa) => ({ x: +k.x.toFixed(4), y: +k.y.toFixed(4), w: +k.w.toFixed(4), h: +k.h.toFixed(4) })

  const [progresso, setProgresso] = useState<number | null>(null)
  /** recusa do app (409) em português simples, à vista ao lado do botão */
  const [recusa, setRecusa] = useState<string | null>(null)
  const placasLigadas = !!placasDoCorte(c, placasLote)
  const placasDesligadas = placasDoCorte(c, placasLote) === false
  const vivo = useRef(true)
  useEffect(() => () => { vivo.current = false }, [])
  /** acompanha a procura até terminar (ela roda em segundo plano no app) */
  async function acompanhar(r: ProcuraPlacas) {
    while (vivo.current && r.estado === 'procurando') {
      setProgresso(r.progresso)
      await new Promise((res) => setTimeout(res, 700))
      r = await apiEditor.procuraPlacas(loteId, c.id)
    }
    if (!vivo.current) return
    setProgresso(null)
    if (r.estado === 'erro') { toast.erro(r.erro ?? 'Não deu para procurar placas.'); return }
    if (r.estado === 'pronto') {
      setPlacas(r.placas)
      if (!r.placas.length) toast.ok('Nenhuma placa encontrada neste corte.')
    }
  }
  async function procurar() {
    if (procurando) return
    setProcurando(true)
    setRecusa(null)
    try {
      await acompanhar(await apiEditor.procurarPlacas(loteId, c.id))
    } catch (e) {
      if (e instanceof ErroApi && e.status === 409) {
        setRecusa(/procura/i.test(e.message)
          ? 'Já tem uma procura de placas rodando em outro corte. Espere ela terminar e clique de novo.'
          : 'Espere os vídeos terminarem de gerar e clique de novo.')
      } else toast.erro(e)
    } finally {
      if (vivo.current) { setProcurando(false); setProgresso(null) }
    }
  }
  // se a janela foi fechada no meio da procura, ao abrir de novo continua acompanhando
  useEffect(() => {
    apiEditor.procuraPlacas(loteId, c.id).then((r) => {
      if (r.estado === 'procurando') { setProcurando(true); void acompanhar(r).finally(() => { if (vivo.current) setProcurando(false) }) }
      else if (r.estado === 'pronto') setPlacas(r.placas)
    }).catch(() => {})
  }, [loteId, c.id]) // eslint-disable-line react-hooks/exhaustive-deps
  const ignorada = (p: PlacaAchada) => (c.placas_ignoradas ?? []).some((g) => g.video === p.video && Math.abs(g.x - p.x) < 0.03 && Math.abs(g.y - p.y) < 0.03)
  const coberta = (p: PlacaAchada) => areas.some((a) => a.video === p.video && a.motivo === 'placa' && Math.abs(a.x - p.x) < 0.03 && Math.abs(a.y - p.y) < 0.03)

  const asel = areas.find((a) => a.id === sel)
  const trechoDe = (a: AreaDesfoque) => bs.find((b) => b.video === a.video && a.inicio != null && Math.abs(b.inicio - a.inicio) < 0.05 && a.fim != null && Math.abs(b.fim - a.fim) < 0.05)

  return (
    <div className="space-y-3">
      {/* lembrete: passageiro */}
      {c.passageiro_autorizou ? (
        <p className="flex items-center gap-1.5 text-[13px] text-texto2"><ShieldCheck className="h-4 w-4 text-sucesso" aria-hidden />Você confirmou que quem aparece autorizou.
          <button type="button" className="font-medium text-texto underline-offset-2 hover:underline" onClick={() => mudar((x) => { x.passageiro_autorizou = false })}>Desfazer</button></p>
      ) : (
        <div className="rounded-xl border border-atencao/25 bg-atencao/[0.06] px-3 py-2.5">
          <p className="flex items-start gap-1.5 text-[13px] font-medium leading-5 text-texto"><ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-atencao" aria-hidden />
            {motorista ? 'Aparece alguém que não é do canal (um passageiro, um desconhecido)? Só poste se a pessoa autorizou. Cena encenada com conhecidos: tudo certo.'
              : 'Aparece alguém que não é do canal (um desconhecido, alguém na rua)? Só poste se a pessoa autorizou. Gente conhecida que topou: tudo certo.'}</p>
          <div className="mt-2 flex flex-wrap gap-2 pl-[22px]">
            <Botao tam="sm" icone={Check} onClick={() => mudar((x) => { x.passageiro_autorizou = true })}>{motorista ? 'Autorizou (ou é encenada)' : 'Autorizou'}</Botao>
            {!c.desfocar && <Botao tam="sm" variante="fantasma" onClick={() => mudar((x) => { x.desfocar = true })}
              title="Desfoca os rostos de quem não é você no vídeo final (a prévia sai sem esse desfoque)">Desfocar as outras pessoas</Botao>}
          </div>
        </div>
      )}

      {/* quadro para desenhar */}
      <div>
        <div className="mb-1.5 flex items-baseline justify-between gap-2">
          <span className="flex items-center gap-1.5 text-[13px] font-medium text-texto"><SquareDashedMousePointer className="h-4 w-4 text-primario-claro" aria-hidden />Arraste no quadro para desfocar uma área</span>
          <span className="num text-[12px] text-texto3">{o ? `${mmss(tempo)} do corte` : ''}</span>
        </div>
        <div ref={quadro} {...palco} className={cx('relative cursor-crosshair touch-none select-none overflow-hidden rounded-xl border border-linha bg-black',
          vertical ? 'mx-auto aspect-[9/16] h-[320px]' : 'aspect-video w-full')}
          onPointerDown={baixar} onPointerMove={mover} onPointerUp={soltar} onPointerCancel={soltar}
          role="application" aria-label="Quadro do vídeo: arraste para marcar a área que vai ficar desfocada">
          {o && <img src={urlQuadro(loteId, o.video, tQuadro)} alt="" draggable={false} className="pointer-events-none h-full w-full object-cover" />}
          {visiveis.map((a) => {
            const k = mov?.id === a.id ? mov.caixa : a
            return (
              <div key={a.id} onPointerDown={(e) => { e.stopPropagation(); (e.target as HTMLElement).setPointerCapture(e.pointerId); setSel(a.id); setMov({ id: a.id, modo: 'mover', x0: ponto(e).x, y0: ponto(e).y, caixa: a, base: a }) }}
                className={cx('absolute cursor-move border-2 backdrop-blur-md', sel === a.id ? 'border-primario' : 'border-white/80')}
                style={{ left: `${k.x * 100}%`, top: `${k.y * 100}%`, width: `${k.w * 100}%`, height: `${k.h * 100}%`, background: 'rgba(255,255,255,.08)' }}
                title={MOTIVOS.find((m) => m.valor === a.motivo)?.rotulo}>
                <span className="absolute -bottom-1.5 -right-1.5 h-3.5 w-3.5 cursor-nwse-resize rounded-sm border-2 border-white bg-primario"
                  onPointerDown={(e) => { e.stopPropagation(); (e.target as HTMLElement).setPointerCapture(e.pointerId); setSel(a.id); setMov({ id: a.id, modo: 'canto', x0: ponto(e).x, y0: ponto(e).y, caixa: a, base: a }) }} />
              </div>
            )
          })}
          {/* placas achadas neste quadro (ainda não decididas) */}
          {o && (placas ?? []).filter((p) => p.video === o.video && o.s >= p.inicio - 0.5 && o.s <= p.fim + 0.5 && !ignorada(p) && !coberta(p)).map((p, i) => (
            <div key={i} className={cx('pointer-events-none absolute border-2 border-dashed', placasLigadas ? 'border-sucesso bg-sucesso/10 backdrop-blur-sm' : 'border-atencao')}
              style={{ left: `${p.x * 100}%`, top: `${p.y * 100}%`, width: `${p.w * 100}%`, height: `${p.h * 100}%` }} />
          ))}
          {novo && <div className="pointer-events-none absolute border-2 border-primario bg-primario/15"
            style={{ left: `${novo.caixa.x * 100}%`, top: `${novo.caixa.y * 100}%`, width: `${novo.caixa.w * 100}%`, height: `${novo.caixa.h * 100}%` }} />}
        </div>
        <p className="mt-1 text-[12px] leading-[18px] text-texto3">Use o player ao lado para achar o momento. A caixa fica presa na cena: bom para {motorista ? 'a tela do celular no painel' : 'uma tela, um documento'} e a placa parada. A prévia mostra o borrão.</p>
      </div>

      {/* áreas */}
      {!!areas.length && (
        <ul className="space-y-1.5" aria-label="Áreas desfocadas">
          {areas.map((a, i) => {
            const tr = trechoDe(a)
            const ondeTc = paraCorte(bs, a.video, a.inicio ?? bs.find((b) => b.video === a.video)?.inicio ?? 0)
            return (
              <li key={a.id} className={cx('flex flex-wrap items-center gap-2 rounded-lg border px-2.5 py-1.5', sel === a.id ? 'border-primario-borda bg-primario-fundo' : 'border-linha bg-painel2/40')}
                onClick={() => setSel(a.id)}>
                <span className="num w-5 text-[12px] text-texto3">{i + 1}.</span>
                <Selecao aria-label={`O que é a área ${i + 1}`} value={a.motivo} className="h-8 w-[178px] text-[13px]"
                  onChange={(e) => { const v = e.target.value as MotivoDesfoque; mudar((x) => { const d = x.desfoques?.find((y) => y.id === a.id); if (d) d.motivo = v }) }}>
                  {MOTIVOS.map((m) => <option key={m.valor} value={m.valor}>{m.rotulo}</option>)}
                </Selecao>
                <Segmentado tam="sm" valor={tr || a.inicio != null ? 'trecho' : 'todo'} mudar={(v) => mudar((x) => {
                  const d = x.desfoques?.find((y) => y.id === a.id)
                  if (!d) return
                  if (v === 'todo') { d.inicio = null; d.fim = null; return }
                  const b = (o && o.video === d.video ? bs[o.k] : null) ?? bs.find((y) => y.video === d.video)
                  if (b) { d.inicio = b.inicio; d.fim = b.fim }
                })} opcoes={[{ valor: 'todo', rotulo: 'Corte todo' }, { valor: 'trecho', rotulo: tr ? `Só o trecho ${tr.k + 1}` : 'Só este trecho' }]} />
                {videos.length > 1 && <span className="text-[12px] text-texto3">vídeo {videos.findIndex((v) => v.id === a.video) + 1}</span>}
                <span className="ml-auto flex items-center">
                  {ondeTc !== null && <Botao tam="sm" variante="fantasma" onClick={(e) => { e.stopPropagation(); ir(ondeTc + 0.5) }}>Ver</Botao>}
                  <BotaoIcone icone={Trash2} rotulo={`Apagar a área ${i + 1}`} onClick={(e) => { e.stopPropagation(); mudar((x) => { x.desfoques = (x.desfoques ?? []).filter((d) => d.id !== a.id) }); setSel(null) }} />
                </span>
              </li>
            )
          })}
        </ul>
      )}
      {asel && !visiveis.some((a) => a.id === asel.id) && (
        <p className="text-[12px] text-texto3">A área {areas.indexOf(asel) + 1} não aparece neste ponto (outro vídeo ou outro trecho).</p>
      )}

      {/* placas automáticas */}
      <div className="rounded-xl border border-linha bg-painel2/40 p-3">
        <Interruptor compacto ligado={placasLigadas} mudar={(v) => mudar((x) => { x.placas_auto = v })}
          rotulo={<>Desfocar placas de carro sozinho{c.placas_auto == null && <span className="ml-2 text-[12px] font-normal text-texto3">{placasLote?.de === 'lote' ? 'padrão deste lote' : 'padrão do canal'}</span>}</>}
          descricao={textoPlacas(c, placasLote) + (placasDesligadas ? '' : ' Nunca é perfeito: placa pequena ou que ocupa quase a tela toda pode escapar. Confira as caixas abaixo e na prévia.')} />
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <Botao tam="sm" icone={procurando ? Loader2 : ScanSearch} carregando={procurando} onClick={procurar}>Procurar placas agora</Botao>
          {progresso !== null && (
            <span className="flex items-center gap-2 text-[12px] text-texto2" role="status">
              <span className="num">Procurando… {Math.round(progresso * 100)}%</span>
              <span className="h-1.5 w-24 overflow-hidden rounded-full bg-painel3" aria-hidden><span className="block h-full bg-primario shadow-fio transition-[width]" style={{ width: `${Math.round(progresso * 100)}%` }} /></span>
              <span className="text-texto3">dá para fechar a janela: continua no app</span>
            </span>
          )}
          {recusa && progresso === null && <span className="text-[12px] text-atencao" role="alert">{recusa}</span>}
          {placas && progresso === null && <span className="text-[12px] text-texto3">{placas.length ? `${placas.length} ${placas.length === 1 ? 'possível placa' : 'possíveis placas'}` : 'Nenhuma placa encontrada'}</span>}
        </div>
        {!placasDesligadas && <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">
          {ia?.ligado
            ? `Usando o detector melhor${ia.segundos_por_minuto ? `: uns ${Math.max(1, Math.round(ia.segundos_por_minuto * minutos))} s neste corte na primeira vez (depois fica guardado)` : ''}.`
            : motorista ? 'Placa pequena ou de longe passando? Baixe o detector melhor (opcional) em Configurações › Canal.'
              : 'Uma placa passou sem borrão? Arraste no quadro, em cima dela, para desfocar à mão.'}
        </p>}
        {!!placas?.length && (
          <ul className="mt-2 space-y-1.5">
            {placas.map((p, i) => {
              const ign = ignorada(p)
              const cob = coberta(p)
              const tc = paraCorte(bs, p.video, p.t)
              return (
                <li key={i} className="flex items-center gap-2.5 rounded-lg border border-linha bg-painel px-2 py-1.5">
                  {/* recorte do quadro em volta da caixa */}
                  <span className="relative h-10 w-[72px] shrink-0 overflow-hidden rounded-md bg-black" aria-hidden>
                    <img src={urlQuadro(loteId, p.video, Math.round(p.t * 2) / 2)} alt="" className="absolute max-w-none"
                      style={{ width: `${(72 / Math.max(p.w * 2.2, 0.05))}px`, left: `${-(p.x - p.w * 0.6) * (72 / Math.max(p.w * 2.2, 0.05))}px`, top: `${-(p.y - p.h * 1.2) * (72 / Math.max(p.w * 2.2, 0.05)) * 9 / 16}px` }} />
                  </span>
                  <span className="min-w-0 flex-1 text-[12px] leading-4 text-texto2">
                    <Car className="mr-1 inline h-3.5 w-3.5 text-texto3" aria-hidden />
                    <span className="num">{tc !== null ? mmss(tc) : mmss(p.t)}</span> · {p.nota >= 0.7 ? 'bem provável' : 'pode ser placa'}
                    <span className="block text-texto3">{ign ? 'Você disse que não é placa' : cob ? 'Vai ser desfocada' : placasLigadas ? 'Vai ser desfocada (automático)' : 'Ainda não desfocada'}</span>
                  </span>
                  {tc !== null && <Botao tam="sm" variante="fantasma" onClick={() => ir(tc)}>Ver</Botao>}
                  {!ign && !cob && <Botao tam="sm" onClick={() => mudar((x) => {
                    x.desfoques = [...(x.desfoques ?? []), { id: novoId(x.desfoques, 'd'), video: p.video, x: p.x, y: p.y, w: p.w, h: p.h, inicio: p.inicio, fim: p.fim, motivo: 'placa' }]
                  })}>Desfocar</Botao>}
                  {!ign && <Botao tam="sm" variante="fantasma" icone={X} onClick={() => mudar((x) => {
                    x.placas_ignoradas = [...(x.placas_ignoradas ?? []), { video: p.video, x: p.x, y: p.y, w: p.w, h: p.h, t: p.t }]
                    x.desfoques = (x.desfoques ?? []).filter((d) => !(d.video === p.video && d.motivo === 'placa' && Math.abs(d.x - p.x) < 0.03 && Math.abs(d.y - p.y) < 0.03))
                  })}>Não é placa</Botao>}
                </li>
              )
            })}
          </ul>
        )}
      </div>
    </div>
  )
}
