import { useEffect, useMemo, useRef, useState } from 'react'
import { AlertTriangle, ArrowLeft, ChevronDown, CircleCheck, Clapperboard, Clock, ListOrdered, Trophy } from 'lucide-react'
import { api } from '../../api/client'
import type { Config, Corte, Lote, PlanoCortes } from '../../api/types'
import { Botao, Cartao, Segmentado, useConfirmar } from '../../components/ui'
import { useHorarios } from '../../lib/contexto'
import { Miniatura, Video } from '../../components/Midia'
import { useToast } from '../../components/Toast'
import { useDados } from '../../lib/hooks'
import { cx, duracaoLonga, plural } from '../../lib/formato'
import { CartaoCorte, rotuloCorte } from './CartaoCorte'
import { IndicadorSalvo } from './IndicadorSalvo'
import { LinhaDoTempo } from './LinhaDoTempo'
import type { usePlano } from './usePlano'

type Edit = ReturnType<typeof usePlano>

export function RevisaoCortes({ lote, plano, edit, config, aoRenderizar, rotuloRender, recarregar, gerando }: {
  lote: Lote
  plano: PlanoCortes
  edit: Edit
  config?: Config
  aoRenderizar: (ids: string[]) => void
  rotuloRender?: (n: number) => string
  recarregar: () => void
  /** O pedido de gerar já saiu: o botão mostra o carregando na hora. */
  gerando?: boolean
}) {
  const toast = useToast()
  const confirmar = useConfirmar()
  const horarios = useHorarios()
  const [reservasAbertas, setReservasAbertas] = useState(false)
  const [reagendando, setReagendando] = useState(false)
  const [ordem, setOrdem] = useState<'nota' | 'video'>('nota')
  const [selecionado, setSelecionado] = useState<string | null>(plano.cortes[0]?.id ?? null)
  const [videoId, setVideoId] = useState(lote.videos[0]?.id ?? 'V1')
  const [atual, setAtual] = useState(0)
  const [mudados, setMudados] = useState<Set<string>>(new Set())
  /** Prévia de um corte tocando grande no lugar do vídeo original. */
  const [assistindo, setAssistindo] = useState<string | null>(null)
  const player = useRef<HTMLVideoElement>(null)
  const longoMin = config?.duracao_longa_min ?? 62
  const exigidos = config?.cortes_longos ?? 2

  const tl = useDados(() => api.linhaDoTempo(lote.id, videoId), [lote.id, videoId])
  const video = lote.videos.find((v) => v.id === videoId)
  const numero = useMemo(() => Object.fromEntries(plano.cortes.map((c, i) => [c.id, i + 1])), [plano.cortes])

  const lista = useMemo(() => {
    const l = [...plano.cortes]
    if (ordem === 'nota') l.sort((a, b) => b.forca - a.forca)
    else l.sort((a, b) => (a.trechos[0]?.video ?? '').localeCompare(b.trechos[0]?.video ?? '') || (a.trechos[0]?.inicio ?? 0) - (b.trechos[0]?.inicio ?? 0))
    return l
  }, [plano.cortes, ordem])

  const aprovados = plano.cortes.filter((c) => c.aprovado)
  const metaPostar = config?.cortes_por_lote ?? 5
  const paraPostar = lista.filter((c) => !c.reserva || c.aprovado)
  const reservas = lista.filter((c) => c.reserva && !c.aprovado)
  const rotuloDe = (c: Corte) => `${rotuloCorte(c, numero[c.id])} · ${c.titulo_gancho.length > 34 ? c.titulo_gancho.slice(0, 33) + '…' : c.titulo_gancho}`
  const total = aprovados.reduce((s, c) => s + c.duracao_estimada, 0)
  const longos = aprovados.filter((c) => c.duracao_estimada >= longoMin).length
  const horarioRepetido = (c: Corte) => c.aprovado && aprovados.some((o) => o.id !== c.id && o.horario === c.horario)
  const repetidos = [...new Set(aprovados.filter(horarioRepetido).map((c) => c.horario))].filter(Boolean).sort()

  // Pede ao motor para redistribuir os horários e aplica POR ID (a ordem que volta pode ser outra).
  async function redistribuir(msgOk: string) {
    setReagendando(true)
    try {
      if (!(await edit.salvar())) return
      const r = await api.reagendar(lote.id)
      const novos = r.plano?.modo === 'cortes' ? r.plano.cortes : []
      edit.mudar((p) => { if (p.modo === 'cortes') p.cortes.forEach((c) => { c.horario = novos.find((x) => x.id === c.id)?.horario ?? '' }); return p })
      toast.ok(msgOk)
    } catch (e) {
      toast.erro(e)
    } finally {
      setReagendando(false)
    }
  }

  async function trocar(reservaId: string, alvoId: string) {
    edit.mudar((p) => {
      if (p.modo !== 'cortes') return p
      const res = p.cortes.find((c) => c.id === reservaId)
      const alvo = p.cortes.find((c) => c.id === alvoId)
      if (res) { res.aprovado = true; res.reserva = false }
      if (alvo) { alvo.aprovado = false; alvo.reserva = true }
      return p
    })
    await redistribuir('Trocado. Os horários foram redistribuídos.')
  }

  async function gerar() {
    const problemas: string[] = []
    if (longos < exigidos) problemas.push(`Só ${longos} dos ${exigidos} cortes longos ${longos === 1 ? 'passa' : 'passam'} de 1 minuto (a regra do canal pede ${exigidos}).`)
    for (const h of horarios) if (!aprovados.some((c) => c.horario === h)) problemas.push(`O horário das ${h} ficou vazio. Use uma reserva.`)
    for (const h of repetidos) problemas.push(`Dois cortes estão às ${h}.`)
    if (problemas.length && !(await confirmar({
      titulo: 'Gerar os vídeos assim mesmo?',
      texto: <ul className="list-disc space-y-1 pl-5">{problemas.map((p) => <li key={p}>{p}</li>)}</ul>,
      confirmar: 'Gerar assim mesmo',
    }))) return
    if (await edit.salvar()) aoRenderizar(aprovados.map((c) => c.id))
  }

  function buscar(t: number) {
    setAtual(t)
    if (player.current) player.current.currentTime = t
  }
  function selecionar(c: Corte) {
    setSelecionado(c.id)
    setAssistindo(null)
    const t = c.trechos[0]
    if (!t) return
    if (t.video !== videoId) setVideoId(t.video)
    setTimeout(() => buscar(t.inicio), t.video !== videoId ? 300 : 0)
  }

  // Guarda quais cortes mudaram algo que aparece no vídeo (para sugerir "Atualizar prévia").
  function mudarCorte(c: Corte, fn: (c: Corte) => void) {
    const visual = (x: Corte) => JSON.stringify([x.trechos, x.modo, x.tirar_pausas, x.desfocar])
    const depois = structuredClone(c)
    fn(depois)
    edit.mudarCorte(c.id, fn)
    if (visual(depois) !== visual(c)) setMudados((s) => new Set(s).add(c.id))
  }

  async function previa(c: Corte) {
    if (!(await edit.salvar())) return
    try {
      edit.marcarLocal((p) => { if (p.modo === 'cortes') { const x = p.cortes.find((y) => y.id === c.id); if (x) x.previa_estado = 'gerando' } })
      await api.gerarPrevia(lote.id, c.id)
      recarregar()
      setMudados((s) => { const n = new Set(s); n.delete(c.id); return n })
    } catch (e) {
      toast.erro(e)
      edit.marcarLocal((p) => { if (p.modo === 'cortes') { const x = p.cortes.find((y) => y.id === c.id); if (x) x.previa_estado = 'erro' } })
    }
  }

  useEffect(() => {
    const v = player.current
    if (!v) return
    const f = () => setAtual(v.currentTime)
    v.addEventListener('timeupdate', f)
    return () => v.removeEventListener('timeupdate', f)
  }, [videoId, video?.url])

  const faixas = plano.cortes.flatMap((c) => c.trechos.filter((t) => t.video === videoId).map((t) => ({
    chave: c.id, rotulo: rotuloCorte(c, numero[c.id]), inicio: t.inicio, fim: t.fim, selecionada: c.id === selecionado, apagada: !c.aprovado,
  })))

  const sel = plano.cortes.find((c) => c.id === selecionado)
  const emPrevia = plano.cortes.find((c) => c.id === assistindo && c.previa_url)

  return (
    <div>
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.08fr)] 2xl:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
        {/* esquerda: vídeo original e linha do tempo */}
        <div className="min-w-0">
          <div className="space-y-4 xl:sticky xl:top-6">
            <Cartao className="overflow-hidden">
              {emPrevia ? (
                <>
                  <div className="flex items-center justify-between gap-3 border-b border-linha px-4 py-2.5">
                    <span className="flex min-w-0 items-center gap-2 text-[13px] font-medium">
                      <Clock className="h-3.5 w-3.5 shrink-0 text-primario-claro" />
                      <span className="truncate">Prévia do corte das {rotuloCorte(emPrevia, numero[emPrevia.id])}</span>
                    </span>
                    <Botao tam="sm" variante="fantasma" icone={ArrowLeft} onClick={() => setAssistindo(null)}>Vídeo original</Botao>
                  </div>
                  <div className="flex justify-center bg-black">
                    <Video key={emPrevia.previa_url} src={emPrevia.previa_url} controls autoPlay
                      className="aspect-[9/16] h-[min(58vh,600px)]" textoSem="Prévia indisponível" />
                  </div>
                  <p className="border-t border-linha px-4 py-2 text-center text-[12px] text-texto3">Prévia em qualidade reduzida, só para revisar. O vídeo final sai em 1080p.</p>
                </>
              ) : (
                <>
                  <div className="flex items-center justify-between gap-3 border-b border-linha px-4 py-2">
                    <span className="shrink-0 text-[13px] font-medium">Vídeo original</span>
                    {lote.videos.length > 1 && (
                      <div className="-my-1 flex min-w-0 gap-1 overflow-x-auto py-1" role="tablist" aria-label="Vídeos do lote">
                        {lote.videos.map((v, i) => (
                          <button key={v.id} type="button" role="tab" aria-selected={v.id === videoId} onClick={() => setVideoId(v.id)}
                            title={`Arquivo ${v.nome}`}
                            className={cx('flex shrink-0 items-center gap-2 rounded-lg border py-1 pl-2.5 pr-2.5 text-left text-[12px] 2xl:pl-1 transition-colors',
                              v.id === videoId ? 'border-primario-borda/60 bg-primario-fundo text-texto' : 'border-transparent text-texto2 hover:bg-painel2 hover:text-texto')}>
                            <Miniatura src={v.miniatura_url} className="hidden h-7 w-12 rounded-[5px] 2xl:block" />
                            <span className="leading-4">
                              <span className="block font-medium">Vídeo {i + 1}</span>
                              <span className="num block text-texto3">{v.duracao >= 60 ? `${Math.round(v.duracao / 60)} min` : `${Math.round(v.duracao)} s`}</span>
                            </span>
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                  <Video ref={player} key={videoId} src={video?.url || null} poster={video?.miniatura_url}
                    controls className="aspect-video w-full" textoSem="O vídeo original aparece aqui" />
                </>
              )}
            </Cartao>
            <Cartao className="p-4">
              <LinhaDoTempo dados={tl.dados} carregando={tl.carregando} faixas={faixas} atual={atual} aoBuscar={buscar}
                aoEscolher={(id) => setSelecionado(id)} />
            </Cartao>
            {sel && (
              <div className="rounded-xl border border-linha bg-painel2/40 px-4 py-3 text-[13px] text-texto2">
                <span className="font-semibold text-texto">{rotuloCorte(sel, numero[sel.id])}</span> · {sel.titulo_gancho}
                <span className="text-texto3"> · {duracaoLonga(sel.duracao_estimada)} depois de tirar as pausas</span>
              </div>
            )}
          </div>
        </div>

        {/* direita: lista de cortes */}
        <div className="min-w-0">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <Segmentado tam="sm" valor={ordem} mudar={setOrdem} opcoes={[
                { valor: 'nota', rotulo: 'Melhor nota', icone: Trophy },
                { valor: 'video', rotulo: 'Ordem no vídeo', icone: ListOrdered },
              ]} />
              <IndicadorSalvo estado={edit.estado} tentar={edit.salvar} />
            </div>
            <div className="flex items-center gap-1">
              {/* abaixo de 1360 px os botões viram só ícone (com dica), para a barra caber numa linha */}
              {([
                { icone: CircleCheck, rotulo: 'Só os do crítico', curto: 'Só do crítico', dica: 'Desmarca os que o crítico sugeriu descartar (as reservas ficam como estão)',
                  fazer: () => edit.mudar((p) => { if (p.modo === 'cortes') p.cortes.forEach((c) => { if (!c.reserva) c.aprovado = c.critica?.veredito !== 'rejeitar' }); return p }) },
                { icone: Clock, rotulo: 'Redistribuir horários', curto: 'Horários', dica: 'Coloca os cortes marcados nos horários do canal (os longos e os mais fortes às 18h e 21h)',
                  fazer: () => redistribuir('Horários redistribuídos.') },
              ]).map((b) => (
                <Botao key={b.rotulo} tam="sm" variante="fantasma" icone={b.icone} title={b.dica} carregando={b.icone === Clock && reagendando} onClick={b.fazer}>
                  <span className="max-[1359px]:hidden">{b.rotulo}</span><span className="min-[1360px]:hidden">{b.curto}</span>
                </Botao>
              ))}
            </div>
          </div>
          <div className="space-y-3">
            {paraPostar.map((c) => (
              <CartaoCorte key={c.id} c={c} numero={numero[c.id]} loteId={lote.id} videos={lote.videos}
                selecionado={c.id === selecionado} longoMin={longoMin} aoSelecionar={() => selecionar(c)}
                mudar={(fn) => mudarCorte(c, fn)}
                aoPrevia={() => previa(c)}
                semOriginais={!!lote.originais_apagados}
                aoAssistir={() => { setSelecionado(c.id); if (c.previa_url) { setAssistindo(c.id); window.scrollTo({ top: 0, behavior: 'smooth' }) } }}
                conflitoHorario={horarioRepetido(c)} mudouDesdePrevia={mudados.has(c.id)} />
            ))}
          </div>
          {reservas.length > 0 && (
            <div className="mt-6">
              <button type="button" onClick={() => setReservasAbertas(!reservasAbertas)} aria-expanded={reservasAbertas}
                className="flex w-full items-center gap-2 rounded-xl border border-linha bg-painel px-4 py-3 text-left hover:border-linha2">
                <ChevronDown className={cx('h-4 w-4 text-texto2 transition-transform', reservasAbertas && 'rotate-180')} />
                <span className="whitespace-nowrap text-[14px] font-medium">Reservas ({reservas.length})</span>
                <span className="text-[13px] text-texto3">· Sugestões extras. Use se algum corte de cima não ficou bom.</span>
              </button>
              {reservasAbertas && (
                <div className="mt-3 space-y-3">
                  {reservas.map((c) => (
                    <CartaoCorte key={c.id} c={c} numero={numero[c.id]} loteId={lote.id} videos={lote.videos}
                      selecionado={c.id === selecionado} longoMin={longoMin} aoSelecionar={() => selecionar(c)}
                      mudar={(fn) => mudarCorte(c, fn)}
                      aoPrevia={() => previa(c)}
                      semOriginais={!!lote.originais_apagados}
                      aoAssistir={() => { setSelecionado(c.id); if (c.previa_url) setAssistindo(c.id) }}
                      trocarPor={aprovados.map((a) => ({ id: a.id, rotulo: rotuloDe(a) }))}
                      aoTrocar={(alvo) => trocar(c.id, alvo)}
                      conflitoHorario={false} mudouDesdePrevia={mudados.has(c.id)} />
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* rodapé fixo */}
      <div className="sticky bottom-0 z-20 -mx-8 mt-6 border-t border-linha bg-fundo/90 px-8 py-3.5 backdrop-blur">
        <div className="flex items-center justify-between gap-6">
          <div className="flex min-w-0 items-center gap-4 whitespace-nowrap text-[14px]">
            <span className="flex items-center gap-2 font-medium"><CircleCheck className="h-[18px] w-[18px] text-sucesso" />{aprovados.length} de {metaPostar} para postar
              {reservas.length > 0 && <span className="font-normal text-texto2">· {plural(reservas.length, 'reserva', 'reservas')}</span>}</span>
            {aprovados.length < metaPostar && (
              <span className="flex items-center gap-1.5 rounded-full bg-atencao/10 px-2.5 py-0.5 text-[12px] font-medium text-atencao">
                <AlertTriangle className="h-3.5 w-3.5" />Falta {metaPostar - aprovados.length}: marque um corte{reservas.length ? ' ou use uma reserva' : ''}
              </span>
            )}
            <span className="text-texto3 max-[1439px]:hidden">·</span>
            <span className="num text-texto2 max-[1439px]:hidden">{duracaoLonga(total)} no total</span>
            <span className="hidden text-texto3 min-[1600px]:inline">·</span>
            <span className="hidden text-texto2 min-[1600px]:inline">Vertical {lote.opcoes?.qualidade ?? '1080p'}</span>
            <span className={cx('flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[12px] font-medium',
              longos >= exigidos ? 'bg-sucesso/10 text-sucesso' : 'bg-atencao/10 text-atencao')}
              title={`Regra do canal: pelo menos ${exigidos} cortes com mais de 1 minuto (vídeo final ≥ 65 s)`}>
              {longos < exigidos && <AlertTriangle className="h-3.5 w-3.5" />}
              {longos} de {exigidos} com +1 min
            </span>
            {repetidos.length > 0 && (
              <span className="flex items-center gap-1.5 rounded-full bg-atencao/10 px-2.5 py-0.5 text-[12px] font-medium text-atencao"
                title="Dois cortes marcados para o mesmo horário. Troque o horário de um deles no cartão.">
                <Clock className="h-3.5 w-3.5" />Horário repetido: {repetidos.join(', ')}
              </span>
            )}
          </div>
          <Botao variante="primario" tam="lg" icone={Clapperboard} disabled={!aprovados.length || !!lote.originais_apagados} carregando={gerando}
            title={lote.originais_apagados ? 'Os vídeos originais deste lote já foram apagados para liberar espaço.' : undefined}
            onClick={gerar}>
            {rotuloRender ? rotuloRender(aprovados.length) : `Gerar ${plural(aprovados.length, 'vídeo', 'vídeos')}`}
          </Botao>
        </div>
      </div>
    </div>
  )
}
