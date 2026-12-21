import { useEffect, useMemo, useRef, useState } from 'react'
import type { LucideIcon } from 'lucide-react'
import { ChevronDown, Gauge, Minus, Music, Package, Plus, Repeat, Snowflake, Sparkles, Trash2, Vibrate, ZoomIn } from 'lucide-react'
import type { Corte, Transcricao, VideoLote } from '../../../api/types'
import type { EdicaoEfeito, EfeitoPronto, EstiloTransicao, Intensidade, TipoEfeito } from '../../../api/tiposEditor'
import { api } from '../../../api/client'
import { apiEditor } from '../../../api/editorApi'
import { Botao, BotaoIcone, Deslizante, Interruptor, Segmentado } from '../../../components/ui'
import { cx, mmss } from '../../../lib/formato'
import { cor } from '../../../lib/tema'
import { CampoTempo } from '../CampoTempo'
import { COR_EFEITO, DICA_EFEITO, DUR_FAIXA, NOME_EFEITO, blocos, novaEdicao, paraCorte, paraOrigem, totalDe } from './tempoCorte'

const ICONE: Record<TipoEfeito, LucideIcon> = {
  velocidade: Gauge, replay: Repeat, congelar: Snowflake, zoom: ZoomIn, tremor: Vibrate, transicao: Sparkles, pronto: Package,
}
const ORDEM: TipoEfeito[] = ['velocidade', 'replay', 'congelar', 'zoom', 'tremor', 'transicao', 'pronto']
const ESTILOS: { valor: EstiloTransicao; rotulo: string }[] = [
  { valor: 'flash', rotulo: 'Clarão' }, { valor: 'preto', rotulo: 'Preto' }, { valor: 'zoom', rotulo: 'Zoom' },
  { valor: 'desfoque', rotulo: 'Desfoque' }, { valor: 'glitch', rotulo: 'Glitch' },
]
const INTENS: { valor: Intensidade; rotulo: string }[] = [{ valor: 'leve', rotulo: 'Leve' }, { valor: 'media', rotulo: 'Média' }, { valor: 'forte', rotulo: 'Forte' }]

/** Faixa de uma camada na linha do tempo, em tempo do corte. */
interface Faixa { id: string; ini: number; fim: number; e: EdicaoEfeito }

function faixasDe(c: Corte): Faixa[] {
  const bs = blocos(c.trechos)
  const out: Faixa[] = []
  for (const e of c.edicoes ?? []) {
    if (e.tipo === 'transicao') {
      const b = bs[e.trecho ?? -1]
      if (b) out.push({ id: e.id, ini: b.t0, fim: b.t0, e })
      continue
    }
    if (e.inteiro) { out.push({ id: e.id, ini: 0, fim: totalDe(bs), e }); continue }
    const a = paraCorte(bs, e.video, e.inicio)
    if (a === null) continue
    const b = paraCorte(bs, e.video, e.fim) ?? a + (e.fim - e.inicio)
    out.push({ id: e.id, ini: a, fim: Math.max(b, a + 0.1), e })
  }
  return out
}

function textoEfeito(e: EdicaoEfeito): string {
  if (e.tipo === 'velocidade') return `${(e.velocidade ?? 1) < 1 ? 'Câmera lenta' : 'Acelerado'} ${String(e.velocidade ?? 1).replace('.', ',')}×`
  if (e.tipo === 'replay') return 'Replay'
  if (e.tipo === 'transicao') return ESTILOS.find((x) => x.valor === e.estilo)?.rotulo ?? 'Transição'
  if (e.tipo === 'pronto') return e.nome ?? 'Efeito pronto'
  return NOME_EFEITO[e.tipo]
}

/** Uma linha da linha do tempo. */
function Pista({ nome, children, altura = 26 }: { nome: string; children: React.ReactNode; altura?: number }) {
  return (
    <div className="flex items-stretch border-t border-linha first:border-t-0">
      <span className="flex w-[78px] shrink-0 items-center border-r border-linha px-2 text-[12px] text-texto3">{nome}</span>
      <div className="relative min-w-0 flex-1" style={{ height: altura }}>{children}</div>
    </div>
  )
}

/** E2: linha do tempo do corte (trechos, legenda, pop-ups/memes/selos/música e as camadas de efeito) e os botões
 *  para pôr um efeito no ponto onde o vídeo está. */
export function EfeitosCorte({ c, loteId, videos, tempo, ir, mudar }: {
  c: Corte
  loteId: string
  videos: VideoLote[]
  tempo: number
  ir: (tc: number) => void
  mudar: (fn: (c: Corte) => void) => void
}) {
  const bs = useMemo(() => blocos(c.trechos), [c.trechos])
  const total = totalDe(bs)
  const [sel, setSel] = useState<string | null>(null)
  const [zoom, setZoom] = useState(1)
  const [escolhendoPronto, setEscolhendoPronto] = useState(false)
  const [fino, setFino] = useState(false)
  const [prontos, setProntos] = useState<EfeitoPronto[] | null>(null)
  useEffect(() => { apiEditor.efeitos().then((d) => setProntos(d.efeitos)).catch(() => setProntos([])) }, [])
  // fala (onde a legenda aparece), dos vídeos do corte
  const [falas, setFalas] = useState<Record<string, Transcricao>>({})
  useEffect(() => {
    for (const v of new Set(c.trechos.map((t) => t.video))) {
      if (falas[v]) continue
      api.transcricao(loteId, v).then((tr) => setFalas((f) => ({ ...f, [v]: tr }))).catch(() => {})
    }
  }, [loteId, c.trechos]) // eslint-disable-line react-hooks/exhaustive-deps

  const faixas = faixasDe(c)
  const selecionada = faixas.find((f) => f.id === sel)
  const refSel = useRef<HTMLDivElement>(null)
  // o painel do efeito escolhido fica à vista (no notebook ele cai embaixo da linha do tempo)
  useEffect(() => { if (sel) setTimeout(() => refSel.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }), 60) }, [sel])
  const caixa = useRef<HTMLDivElement>(null)
  const [larg, setLarg] = useState(600)
  useEffect(() => {
    const el = caixa.current
    if (!el) return
    const ro = new ResizeObserver(() => setLarg(el.clientWidth))
    ro.observe(el)
    setLarg(el.clientWidth)
    return () => ro.disconnect()
  }, [])
  const W = Math.max(200, (larg - 78) * zoom)
  const px = (t: number) => (t / Math.max(total, 0.1)) * W

  // arrastar uma camada (mover o bloco inteiro, ou só a ponta direita = duração): prévia local, grava ao soltar
  const [arr, setArr] = useState<null | { id: string; modo: 'mover' | 'fim'; x0: number; ini: number; fim: number; dIni: number; dFim: number }>(null)
  function comecar(e: React.PointerEvent, f: Faixa, modo: 'mover' | 'fim') {
    e.stopPropagation()
    ;(e.target as HTMLElement).setPointerCapture(e.pointerId)
    setSel(f.id)
    setArr({ id: f.id, modo, x0: e.clientX, ini: f.ini, fim: f.fim, dIni: 0, dFim: 0 })
  }
  function arrastar(e: React.PointerEvent) {
    if (!arr) return
    const d = ((e.clientX - arr.x0) / W) * total
    if (arr.modo === 'mover') {
      const dd = Math.max(-arr.ini, Math.min(d, total - arr.fim))
      setArr({ ...arr, dIni: dd, dFim: dd })
    } else setArr({ ...arr, dFim: Math.max(d, 0.3 - (arr.fim - arr.ini)) })
  }
  function soltar() {
    if (!arr) return
    const a = arr
    setArr(null)
    if (Math.abs(a.dIni) < 0.03 && Math.abs(a.dFim) < 0.03) return
    mudar((x) => {
      const e = x.edicoes?.find((y) => y.id === a.id)
      if (!e) return
      if (e.tipo === 'transicao') {           // a transição vai para a emenda mais perto
        const alvo = a.ini + a.dIni
        const k = bs.slice(1).reduce((m, b) => (Math.abs(b.t0 - alvo) < Math.abs(bs[m].t0 - alvo) ? b.k : m), 1)
        if (bs[k]) { e.trecho = k; e.video = bs[k].video; e.inicio = e.fim = bs[k].inicio }
        return
      }
      const ini = a.ini + a.dIni
      const o = paraOrigem(bs, ini)
      if (!o) return
      const bloco = bs[o.k]
      const faixa = DUR_FAIXA[e.tipo as Exclude<TipoEfeito, 'transicao'>]
      const dur = Math.min(Math.max(a.fim + a.dFim - ini, faixa[0]), faixa[1])
      e.video = o.video
      e.inicio = +o.s.toFixed(2)
      e.fim = +Math.min(o.s + dur, bloco.fim + (e.tipo === 'velocidade' ? 0 : 0)).toFixed(2)
    })
  }

  function adicionar(tipo: TipoEfeito, extra: Partial<EdicaoEfeito> = {}) {
    const nova = novaEdicao(c, tipo, tempo, extra)
    if (!nova) return
    mudar((x) => { x.edicoes = [...(x.edicoes ?? []), nova] })
    setSel(nova.id)
  }
  function mudarSel(fn: (e: EdicaoEfeito) => void) {
    if (!sel) return
    mudar((x) => { const e = x.edicoes?.find((y) => y.id === sel); if (e) fn(e) })
  }
  function apagar(id: string) {
    mudar((x) => { x.edicoes = (x.edicoes ?? []).filter((e) => e.id !== id) })
    setSel(null)
  }

  // pop-ups, memes e emojis do último vídeo gerado (tempo final): aproximados para o tempo do corte
  const fator = c.duracao_estimada > 0 ? total / c.duracao_estimada : 1
  const ef = (c.efeitos_usados ?? {}) as Record<string, unknown>
  const extras: { t: number; rotulo: string; cor: string }[] = [
    ...((ef.popups as [number, string][] | undefined) ?? []).map(([t, txt]) => ({ t: t * fator, rotulo: txt, cor: cor('tl-popup') })),
    ...(ef.meme ? [{ t: (ef.meme as [number, string])[0] * fator, rotulo: `Meme: ${(ef.meme as [number, string])[1]}`, cor: cor('tl-meme') }] : []),
    ...(c.selos ?? []).map((s) => ({ t: s.t, rotulo: s.texto, cor: cor('tl-selo') })),
    ...(c.emojis ?? []).map((e) => ({ t: paraCorte(bs, e.video, e.tempo) ?? -1, rotulo: `Emoji ${e.emoji}`, cor: cor('tl-emoji') })),
    ...(c.ocultar ?? []).filter((o) => o.acao === 'bipar').map((o) => ({ t: paraCorte(bs, o.video, o.inicio) ?? -1, rotulo: `Bipe: ${o.motivo}`, cor: cor('tl-bipe') })),
  ].filter((x) => x.t >= 0 && x.t <= total)
  const musica = typeof ef.musica === 'string' && ef.musica ? ef.musica : null
  const falasCorte = bs.flatMap((b) => (falas[b.video]?.segmentos ?? [])
    .filter((s) => s.fim > b.inicio && s.ini < b.fim)
    .map((s) => ({ ini: b.t0 + Math.max(s.ini, b.inicio) - b.inicio, fim: b.t0 + Math.min(s.fim, b.fim) - b.inicio, texto: s.texto })))

  const marcas = useMemo(() => {
    const passo = [1, 2, 5, 10, 15, 30, 60].find((p) => (p / Math.max(total, 1)) * W >= 56) ?? 60
    const l: number[] = []
    for (let t = 0; t <= total + 1e-6; t += passo) l.push(t)
    return l
  }, [total, W])

  const clicarFundo = (e: React.MouseEvent<HTMLDivElement>) => {
    const r = e.currentTarget.getBoundingClientRect()
    ir(Math.max(0, Math.min(((e.clientX - r.left) / r.width) * total, total)))
  }
  const baixados = (prontos ?? []).filter((p) => p.baixado)

  return (
    <div className="space-y-3">
      {/* adicionar no ponto atual */}
      <div>
        <div className="mb-1.5 flex items-baseline justify-between gap-2">
          <span className="text-[13px] font-medium text-texto">Pôr um efeito em <span className="num">{mmss(tempo)}</span></span>
          <span className="text-[12px] text-texto3">Pare o vídeo no ponto e clique</span>
        </div>
        <div className="grid grid-cols-4 gap-1.5 2xl:grid-cols-7">
          {ORDEM.map((t) => {
            const Ic = ICONE[t]
            const semEmenda = t === 'transicao' && bs.length < 2
            return (
              <button key={t} type="button" disabled={semEmenda} title={semEmenda ? 'A transição entra entre dois trechos: este corte tem um só.' : DICA_EFEITO[t]}
                onClick={() => (t === 'pronto' ? setEscolhendoPronto((v) => !v) : adicionar(t))}
                aria-expanded={t === 'pronto' ? escolhendoPronto : undefined}
                className={cx('flex h-10 items-center justify-center gap-1.5 rounded-lg border px-1.5 text-[13px] leading-4 transition-colors disabled:opacity-40',
                  t === 'pronto' && escolhendoPronto ? 'border-primario-borda bg-primario-fundo text-texto' : 'border-linha bg-painel2 text-texto2 hover:border-linha2 hover:text-texto')}>
                <Ic className="h-4 w-4" style={{ color: t === 'transicao' ? undefined : COR_EFEITO[t] }} aria-hidden />
                <span className="truncate">{t === 'zoom' ? 'Zoom' : t === 'pronto' ? 'Efeito pronto' : NOME_EFEITO[t]}</span>
              </button>
            )
          })}
        </div>
        {escolhendoPronto && (
          <div className="mt-2 animate-entra rounded-xl border border-linha bg-painel2/50 p-2.5">
            {prontos === null ? <p className="text-[13px] text-texto3">Carregando…</p> : !baixados.length ? (
              <p className="text-[13px] leading-5 text-texto2">Nenhum efeito pronto baixado ainda. Baixe ou importe em <span className="font-medium text-texto">Efeitos prontos</span> (menu do lado) e volte aqui.</p>
            ) : (
              <div className="max-h-[132px] space-y-2 overflow-y-auto pr-1">
                {([['som', 'Sons'], ['visual', 'Visuais'], ['animacao', 'Animações do app']] as const).map(([g, nome]) => {
                  const itens = baixados.filter((p) => (g === 'som' ? p.tipo === 'som' : g === 'animacao' ? p.tipo === 'animacao' : !['som', 'animacao'].includes(p.tipo)))
                  if (!itens.length) return null
                  return (
                    <div key={g}>
                      <span className="mb-1 block text-[12px] text-texto3">{nome}</span>
                      <div className="flex flex-wrap gap-1.5">
                        {itens.map((p) => (
                          <button key={p.id} type="button" onClick={() => {
                            const dur = Math.min(Math.max(p.duracao ?? 1.5, 0.3), p.tipo === 'som' ? 3 : 2.5)
                            const o = paraOrigem(bs, tempo)
                            // moldura REC: o vídeo todo (do 1º ao último quadro)
                            if (p.id === 'moldura_rec') adicionar('pronto', { efeito: p.id, nome: p.nome, origem: p.origem, inteiro: true, inicio: bs[0].inicio, fim: bs[0].fim })
                            else if (o) adicionar('pronto', { efeito: p.id, nome: p.nome, origem: p.origem, inicio: o.s, fim: o.s + dur })
                            setEscolhendoPronto(false)
                          }}
                            className="inline-flex h-8 items-center gap-1.5 rounded-full border border-linha bg-painel px-3 text-[13px] text-texto2 hover:border-primario-borda hover:text-texto">
                            {p.tipo === 'som' ? <Music className="h-3.5 w-3.5" /> : <Sparkles className="h-3.5 w-3.5" />}{p.nome}
                          </button>
                        ))}
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        )}
      </div>

      {/* linha do tempo */}
      <div>
        <div className="mb-1 flex items-center justify-between">
          <span className="text-[12px] text-texto3">Clique para ir ao ponto · arraste um efeito para mudar de lugar</span>
          <span className="flex items-center gap-0.5">
            <BotaoIcone icone={Minus} rotulo="Diminuir zoom da linha do tempo" disabled={zoom <= 1} onClick={() => setZoom((z) => Math.max(1, z / 2))} className="h-7 w-7" />
            <span className="num w-7 text-center text-[12px] text-texto2">{zoom}×</span>
            <BotaoIcone icone={Plus} rotulo="Aumentar zoom da linha do tempo" disabled={zoom >= 8} onClick={() => setZoom((z) => Math.min(8, z * 2))} className="h-7 w-7" />
          </span>
        </div>
        <div ref={caixa} className="overflow-x-auto rounded-xl border border-linha bg-tl-fundo" onPointerMove={arrastar} onPointerUp={soltar}>
          <div className="relative" style={{ width: W + 78 }}>
            {/* cabeça de leitura */}
            <span className="pointer-events-none absolute inset-y-0 z-20 w-[2px] bg-texto" style={{ left: 78 + px(Math.min(tempo, total)) }} aria-hidden />
            <Pista nome="" altura={18}>
              <div className="absolute inset-0 cursor-pointer" onClick={clicarFundo}>
                {marcas.map((t) => <span key={t} className="num absolute top-0.5 pl-1 text-[11px] text-texto3" style={{ left: px(t) }}>
                  <span className="absolute left-0 top-0 h-2 w-px bg-tl-grade" />{mmss(t)}</span>)}
              </div>
            </Pista>
            <Pista nome="Trechos">
              <div className="absolute inset-0 cursor-pointer" onClick={clicarFundo}>
                {bs.map((b) => (
                  <span key={b.k} className={cx('absolute inset-y-1 flex items-center overflow-hidden rounded-[5px] pr-1.5 text-[11px] font-semibold', b.k ? 'pl-4' : 'pl-1.5', b.k % 2 ? 'bg-tl-corte-par' : 'bg-tl-corte')}
                    style={{ left: px(b.t0) + 1, width: Math.max(px(b.dur) - 2, 2) }} title={`Trecho ${b.k + 1}: ${mmss(b.inicio)}–${mmss(b.fim)} do vídeo ${videos.findIndex((v) => v.id === b.video) + 1}`}>
                    <span className="truncate text-tl-corte-texto">{b.k + 1}</span>
                  </span>
                ))}
              </div>
              {/* emendas: ponto para escolher a transição */}
              {bs.slice(1).map((b) => {
                const tem = faixas.find((f) => f.e.tipo === 'transicao' && f.e.trecho === b.k)
                return (
                  <button key={`em${b.k}`} type="button" onClick={(e) => { e.stopPropagation(); if (tem) setSel(tem.id); else { ir(b.t0); const n = novaEdicao(c, 'transicao', b.t0 + 0.01); if (n) { mudar((x) => { x.edicoes = [...(x.edicoes ?? []), { ...n, trecho: b.k, video: b.video, inicio: b.inicio, fim: b.inicio }] }); setSel(n.id) } } }}
                    title={tem ? `Transição: ${textoEfeito(tem.e)}` : 'Pôr uma transição nesta emenda'} aria-label={tem ? `Transição antes do trecho ${b.k + 1}` : `Pôr transição antes do trecho ${b.k + 1}`}
                    className="group/em absolute top-1/2 z-10 flex h-6 w-6 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-md outline-none focus-visible:ring-2 focus-visible:ring-foco"
                    style={{ left: px(b.t0) }}>
                    {/* alvo de 24 px; o losango é só o desenho */}
                    <span aria-hidden className={cx('h-3 w-3 rotate-45 rounded-[2px] border',
                      tem ? 'border-tl-marca bg-tl-marca' : 'border-texto2 bg-painel group-hover/em:border-tl-marca', sel === tem?.id && 'ring-2 ring-primario-contorno')} />
                  </button>
                )
              })}
            </Pista>
            <Pista nome="Legenda" altura={20}>
              <div className="absolute inset-0 cursor-pointer" onClick={clicarFundo}>
                {falasCorte.map((f, i) => <span key={i} className="absolute top-[7px] h-1.5 rounded-full bg-texto3/70" title={f.texto}
                  style={{ left: px(f.ini), width: Math.max(px(f.fim - f.ini), 2) }} />)}
              </div>
            </Pista>
            <Pista nome="Enfeites" altura={22}>
              <div className="absolute inset-0 cursor-pointer" onClick={clicarFundo}>
                {musica && <span className="absolute inset-x-0 bottom-0.5 h-1 rounded-full bg-tl-musica/50" title={`Música: ${musica}`} />}
                {extras.map((x, i) => <span key={i} className="absolute top-1 h-3 w-1.5 -translate-x-1/2 rounded-sm" style={{ left: px(x.t), background: x.cor }} title={x.rotulo} />)}
              </div>
            </Pista>
            <Pista nome="Efeitos" altura={34}>
              <div className="absolute inset-0 cursor-pointer" onClick={clicarFundo}>
                {faixas.filter((f) => f.e.tipo !== 'transicao').map((f) => {
                  const a = arr?.id === f.id ? f.ini + arr.dIni : f.ini
                  const b = arr?.id === f.id ? f.fim + arr.dFim : f.fim
                  const Ic = ICONE[f.e.tipo]
                  return (
                    <div key={f.id} role="button" tabIndex={0} aria-label={`${textoEfeito(f.e)} em ${mmss(a)}`}
                      onClick={(e) => { e.stopPropagation(); setSel(f.id) }} onKeyDown={(e) => e.key === 'Enter' && setSel(f.id)}
                      onPointerDown={(e) => comecar(e, f, 'mover')}
                      className={cx('absolute top-1 flex h-[26px] touch-none items-center gap-1 overflow-hidden rounded-md px-1 text-[11px] font-semibold text-ef-texto',
                        f.e.ligado === false && 'opacity-40', sel === f.id ? 'ring-2 ring-tl-marca' : '')}
                      style={{ left: px(a), width: Math.max(px(b - a), 16), background: COR_EFEITO[f.e.tipo] }} title={`${textoEfeito(f.e)} · ${mmss(a)}`}>
                      <Ic className="h-3 w-3 shrink-0" aria-hidden /><span className="truncate">{textoEfeito(f.e)}</span>
                      <span className="absolute inset-y-0 right-0 w-2 cursor-ew-resize" onPointerDown={(e) => comecar(e, f, 'fim')} aria-hidden />
                    </div>
                  )
                })}
              </div>
            </Pista>
          </div>
        </div>
        <div className="mt-1 flex flex-wrap gap-x-3 gap-y-0.5 text-[12px] text-texto3">
          <span className="flex items-center gap-1"><span className="h-2 w-2 rounded-sm bg-tl-popup" />Pop-up de R$</span>
          <span className="flex items-center gap-1"><span className="h-2 w-2 rounded-sm bg-tl-selo" />Selo</span>
          <span className="flex items-center gap-1"><span className="h-2 w-2 rounded-sm bg-tl-meme" />Meme</span>
          <span className="flex items-center gap-1"><span className="h-2 w-2 rounded-sm bg-tl-bipe" />Bipe</span>
          {!c.efeitos_usados && <span>· pop-ups e memes aparecem aqui depois da primeira prévia</span>}
        </div>
      </div>

      {/* efeitos que ficaram fora dos trechos (o trecho foi encurtado ou trocado): não entram no vídeo */}
      {(() => {
        const fora = (c.edicoes ?? []).filter((e) => !faixas.some((f) => f.id === e.id))
        if (!fora.length) return null
        return (
          <p className="flex flex-wrap items-center gap-x-2 text-[12px] text-texto2">
            {fora.length === 1 ? '1 efeito ficou fora dos trechos' : `${fora.length} efeitos ficaram fora dos trechos`} e não entra{fora.length === 1 ? '' : 'm'} no vídeo.
            <button type="button" className="font-medium text-texto underline-offset-2 hover:underline"
              onClick={() => mudar((x) => { x.edicoes = (x.edicoes ?? []).filter((e) => !fora.some((f) => f.id === e.id)) })}>Apagar</button>
          </p>
        )
      })()}
      {/* o efeito escolhido */}
      {selecionada ? (
        <div ref={refSel} className="animate-entra scroll-mb-16 rounded-xl border border-linha bg-painel2/40 p-3">
          <div className="flex items-center gap-2">
            {(() => { const Ic = ICONE[selecionada.e.tipo]; return <Ic className="h-4 w-4" style={{ color: COR_EFEITO[selecionada.e.tipo] }} aria-hidden /> })()}
            <span className="text-[14px] font-semibold text-texto">{textoEfeito(selecionada.e)}</span>
            <span className="num text-[12px] text-texto3">em {mmss(selecionada.ini)}{selecionada.e.tipo !== 'transicao' ? ` · ${String(Math.round((selecionada.fim - selecionada.ini) * 10) / 10).replace('.', ',')} s` : ''}</span>
            <span className="ml-auto flex items-center gap-1">
              <Interruptor ligado={selecionada.e.ligado !== false} ariaLabel="Efeito ligado" mudar={(v) => mudarSel((e) => { e.ligado = v })} />
              <BotaoIcone icone={Trash2} rotulo="Apagar este efeito" onClick={() => apagar(selecionada.id)} />
            </span>
          </div>
          <p className="mt-1 text-[12px] leading-[18px] text-texto3">{DICA_EFEITO[selecionada.e.tipo]}</p>
          <div className="mt-2 space-y-2">
            {selecionada.e.tipo === 'velocidade' && (
              <Segmentado tam="sm" valor={String(selecionada.e.velocidade ?? 0.5)} mudar={(v) => mudarSel((e) => { e.velocidade = Number(v) })}
                opcoes={['0.5', '0.75', '1.5', '2'].map((v) => ({ valor: v, rotulo: `${v.replace('.', ',')}×` }))} />
            )}
            {selecionada.e.tipo === 'replay' && (
              <Segmentado tam="sm" valor={String(selecionada.e.velocidade ?? 0.7)} mudar={(v) => mudarSel((e) => { e.velocidade = Number(v) })}
                opcoes={[{ valor: '0.5', rotulo: 'Bem lento' }, { valor: '0.7', rotulo: 'Lento' }, { valor: '1', rotulo: 'Normal' }]} />
            )}
            {(selecionada.e.tipo === 'zoom' || selecionada.e.tipo === 'tremor') && (
              <Segmentado tam="sm" valor={selecionada.e.intensidade ?? 'media'} mudar={(v) => mudarSel((e) => { e.intensidade = v })} opcoes={INTENS} />
            )}
            {selecionada.e.tipo === 'transicao' && (
              <Segmentado tam="sm" valor={selecionada.e.estilo ?? 'flash'} mudar={(v) => mudarSel((e) => { e.estilo = v })} opcoes={ESTILOS} />
            )}
            {selecionada.e.tipo === 'pronto' && selecionada.e.origem === 'animacao' && (
              <Interruptor compacto ligado={!!selecionada.e.inteiro} mudar={(v) => mudarSel((e) => { e.inteiro = v })}
                rotulo="O vídeo todo" descricao="Do primeiro ao último quadro do corte (ex.: moldura REC)." />
            )}
            {selecionada.e.tipo !== 'transicao' && !selecionada.e.inteiro && (
              <Deslizante rotulo="Duração" sufixo=" s" passo={0.1}
                min={DUR_FAIXA[selecionada.e.tipo][0]} max={Math.min(DUR_FAIXA[selecionada.e.tipo][1], 10)}
                valor={Math.round((selecionada.e.fim - selecionada.e.inicio) * 10) / 10}
                mudar={(v) => mudarSel((e) => { e.fim = +(e.inicio + v).toFixed(2) })} />
            )}
            <button type="button" onClick={() => setFino((f) => !f)} aria-expanded={fino}
              className="flex items-center gap-1 text-[12px] text-texto2 hover:text-texto">
              <ChevronDown className={cx('h-3.5 w-3.5 transition-transform', fino && 'rotate-180')} />Ajuste fino
            </button>
            {fino && selecionada.e.tipo !== 'transicao' && (
              <div className="flex flex-wrap items-center gap-2 text-[12px] text-texto2">
                <span>Começa no corte em</span>
                <CampoTempo rotulo="Começo do efeito no corte" valor={selecionada.ini} max={total}
                  mudar={(s) => { const o = paraOrigem(bs, s); if (o) mudarSel((e) => { const d = e.fim - e.inicio; e.video = o.video; e.inicio = +o.s.toFixed(2); e.fim = +(o.s + d).toFixed(2) }) }} />
                <Botao tam="sm" variante="fantasma" onClick={() => ir(selecionada.ini)}>Ir para o efeito</Botao>
              </div>
            )}
            {fino && selecionada.e.tipo === 'pronto' && selecionada.e.efeito === 'contador_rs' && (
              <label className="flex items-center gap-2 text-[12px] text-texto2">Valor em R$
                <input type="number" min={0} step={1} value={selecionada.e.valor ?? ''} onChange={(ev) => mudarSel((e) => { e.valor = ev.target.value === '' ? undefined : Number(ev.target.value) })}
                  className="num h-8 w-24 rounded-lg border border-contorno bg-campo px-2 text-[13px]" />
              </label>
            )}
          </div>
        </div>
      ) : (
        <p className="text-[12px] leading-[18px] text-texto3">{faixas.length ? 'Clique num efeito da linha do tempo para mudar ou apagar.' : 'Nenhum efeito ainda. O vídeo sai como o app montou; os efeitos são um extra.'}</p>
      )}
    </div>
  )
}
