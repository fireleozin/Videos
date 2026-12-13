import { useEffect, useMemo, useRef, useState } from 'react'
import { AlertTriangle, CheckCheck, CircleCheck, Clapperboard, ListOrdered, Trophy } from 'lucide-react'
import { api } from '../../api/client'
import type { Config, Corte, Lote, PlanoCortes } from '../../api/types'
import { Botao, Cartao, Segmentado } from '../../components/ui'
import { Video } from '../../components/Midia'
import { useToast } from '../../components/Toast'
import { useDados } from '../../lib/hooks'
import { cx, duracaoLonga, plural } from '../../lib/formato'
import { CartaoCorte } from './CartaoCorte'
import { IndicadorSalvo } from './IndicadorSalvo'
import { LinhaDoTempo } from './LinhaDoTempo'
import type { usePlano } from './usePlano'

type Edit = ReturnType<typeof usePlano>

export function RevisaoCortes({ lote, plano, edit, config, aoRenderizar, rotuloRender, recarregar }: {
  lote: Lote
  plano: PlanoCortes
  edit: Edit
  config?: Config
  aoRenderizar: (ids: string[]) => void
  rotuloRender?: (n: number) => string
  recarregar: () => void
}) {
  const toast = useToast()
  const [ordem, setOrdem] = useState<'nota' | 'video'>('nota')
  const [selecionado, setSelecionado] = useState<string | null>(plano.cortes[0]?.id ?? null)
  const [videoId, setVideoId] = useState(lote.videos[0]?.id ?? 'V1')
  const [atual, setAtual] = useState(0)
  const [mudados, setMudados] = useState<Set<string>>(new Set())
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
  const total = aprovados.reduce((s, c) => s + c.duracao_estimada, 0)
  const longos = aprovados.filter((c) => c.duracao_estimada >= longoMin).length
  const horarioRepetido = (c: Corte) => c.aprovado && aprovados.some((o) => o.id !== c.id && o.horario === c.horario)

  function buscar(t: number) {
    setAtual(t)
    if (player.current) player.current.currentTime = t
  }
  function selecionar(c: Corte) {
    setSelecionado(c.id)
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
    chave: c.id, rotulo: `#${numero[c.id]}`, inicio: t.inicio, fim: t.fim, selecionada: c.id === selecionado, apagada: !c.aprovado,
  })))

  const sel = plano.cortes.find((c) => c.id === selecionado)

  return (
    <div>
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.08fr)] 2xl:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
        {/* esquerda: vídeo original e linha do tempo */}
        <div className="min-w-0">
          <div className="space-y-4 xl:sticky xl:top-6">
            <Cartao className="overflow-hidden">
              <div className="flex items-center justify-between gap-3 border-b border-linha px-4 py-2.5">
                <span className="truncate text-[13px] font-medium">Vídeo original</span>
                {lote.videos.length > 1 && (
                  <Segmentado tam="sm" valor={videoId} mudar={setVideoId}
                    opcoes={lote.videos.map((v) => ({ valor: v.id, rotulo: <span title={v.nome}>{v.id} · {v.nome.length > 14 ? v.nome.slice(0, 13) + '…' : v.nome}</span> }))} />
                )}
              </div>
              <Video ref={player} key={videoId} src={video?.url || null} poster={video?.miniatura_url}
                controls className="aspect-video w-full" textoSem="O vídeo original aparece aqui" />
            </Cartao>
            <Cartao className="p-4">
              <LinhaDoTempo dados={tl.dados} carregando={tl.carregando} faixas={faixas} atual={atual} aoBuscar={buscar}
                aoEscolher={(id) => setSelecionado(id)} />
            </Cartao>
            {sel && (
              <div className="rounded-xl border border-linha bg-painel2/40 px-4 py-3 text-[13px] text-texto2">
                <span className="font-semibold text-violeta-claro">#{numero[sel.id]}</span> {sel.titulo_gancho}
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
              <Botao tam="sm" variante="fantasma" icone={CheckCheck} onClick={() => edit.mudar((p) => { if (p.modo === 'cortes') p.cortes.forEach((c) => (c.aprovado = true)); return p })}>Selecionar todos</Botao>
              <Botao tam="sm" variante="fantasma" icone={CircleCheck} title="Desmarca os que o crítico sugeriu descartar"
                onClick={() => edit.mudar((p) => { if (p.modo === 'cortes') p.cortes.forEach((c) => (c.aprovado = c.critica?.veredito !== 'rejeitar')); return p })}>Só os do crítico</Botao>
            </div>
          </div>
          <div className="space-y-3">
            {lista.map((c) => (
              <CartaoCorte key={c.id} c={c} numero={numero[c.id]} loteId={lote.id} videos={lote.videos}
                selecionado={c.id === selecionado} longoMin={longoMin} aoSelecionar={() => selecionar(c)}
                mudar={(fn) => mudarCorte(c, fn)}
                aoPrevia={() => previa(c)} conflitoHorario={horarioRepetido(c)} mudouDesdePrevia={mudados.has(c.id)} />
            ))}
          </div>
        </div>
      </div>

      {/* rodapé fixo */}
      <div className="sticky bottom-0 z-20 -mx-8 mt-6 border-t border-linha bg-fundo/90 px-8 py-3.5 backdrop-blur">
        <div className="flex items-center justify-between gap-6">
          <div className="flex min-w-0 items-center gap-4 whitespace-nowrap text-[14px]">
            <span className="flex items-center gap-2 font-medium"><CircleCheck className="h-[18px] w-[18px] text-verde" />{aprovados.length} de {plano.cortes.length} selecionados</span>
            <span className="text-texto3">·</span>
            <span className="num text-texto2">{duracaoLonga(total)} no total</span>
            <span className="hidden text-texto3 xl:inline">·</span>
            <span className="hidden text-texto2 xl:inline">Vertical {lote.opcoes?.qualidade ?? '1080p'}</span>
            <span className={cx('flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[12px] font-medium',
              longos >= exigidos ? 'bg-verde/10 text-verde' : 'bg-faixa/10 text-faixa')}
              title={`Regra do canal: pelo menos ${exigidos} cortes com mais de 1 minuto (vídeo final ≥ 65 s)`}>
              {longos < exigidos && <AlertTriangle className="h-3.5 w-3.5" />}
              {longos} de {exigidos} com +1 min
            </span>
          </div>
          <Botao variante="primario" tam="lg" icone={Clapperboard} disabled={!aprovados.length}
            onClick={async () => { if (await edit.salvar()) aoRenderizar(aprovados.map((c) => c.id)) }}>
            {rotuloRender ? rotuloRender(aprovados.length) : `Renderizar ${plural(aprovados.length, 'corte', 'cortes')}`}
          </Botao>
        </div>
      </div>
    </div>
  )
}
