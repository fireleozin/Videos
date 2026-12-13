import { memo, useState } from 'react'
import {
  AlertTriangle, Check, CircleCheck, CircleSlash, Clock, Loader2, Play, Plus, RefreshCw, SlidersHorizontal, Sparkles,
  Trash2, Wrench,
} from 'lucide-react'
import type { Corte, Enquadramento, VideoLote } from '../../api/types'
import { urlMiniatura } from '../../api/client'
import { AnelNota, Botao, BotaoIcone, Interruptor, Selecao, Selo } from '../../components/ui'
import { Video } from '../../components/Midia'
import { HORARIOS, cx, mmss, mmss2 } from '../../lib/formato'
import { useFora } from '../../lib/hooks'
import { CampoTempo } from './CampoTempo'

export const MODOS: { id: Enquadramento; nome: string }[] = [
  { id: 'auto', nome: 'Automático (segue os rostos)' },
  { id: 'rosto', nome: 'Rosto (recorte seguindo o rosto)' },
  { id: 'duplo', nome: 'Dois rostos (empilhado)' },
  { id: 'cinema', nome: 'Vídeo inteiro com fundo desfocado' },
]

const VEREDITO = {
  aprovar: { cor: 'verde' as const, texto: 'Crítico aprovou', icone: CircleCheck },
  ajustar: { cor: 'amarelo' as const, texto: 'Crítico ajustou', icone: Wrench },
  rejeitar: { cor: 'vermelho' as const, texto: 'Crítico sugere descartar', icone: CircleSlash },
}

function MaisAjustes({ c, videos, mudar }: { c: Corte; videos: VideoLote[]; mudar: (fn: (c: Corte) => void) => void }) {
  const maxDe = (v: string) => videos.find((x) => x.id === v)?.duracao
  return (
    <div className="absolute bottom-11 right-0 z-30 w-[440px] animate-entra rounded-xl border border-linha2 bg-painel p-4 shadow-flutua">
      <div className="mb-3 text-[14px] font-semibold">Mais ajustes</div>
      <label className="rotulo" htmlFor={`modo-${c.id}`}>Enquadramento</label>
      <Selecao id={`modo-${c.id}`} value={c.modo} onChange={(e) => mudar((x) => { x.modo = e.target.value as Enquadramento })}>
        {MODOS.map((m) => <option key={m.id} value={m.id}>{m.nome}</option>)}
      </Selecao>
      <div className="mt-2 divide-y divide-linha">
        <Interruptor compacto ligado={c.tirar_pausas} mudar={(v) => mudar((x) => { x.tirar_pausas = v })} rotulo="Tirar pausas"
          descricao="Cortes secos nos silêncios; risadas e reações ficam." />
        <Interruptor compacto ligado={c.desfocar} mudar={(v) => mudar((x) => { x.desfocar = v })} rotulo="Desfocar passageiros"
          descricao="Desligue nas cenas encenadas." />
      </div>
      <div className="mt-3 flex items-center justify-between">
        <span className="text-[13px] font-medium text-texto2">Trechos do vídeo original</span>
        <span className="text-[12px] text-texto3">mm:ss</span>
      </div>
      <div className="mt-2 space-y-1.5">
        {c.trechos.map((t, i) => (
          <div key={i} className="flex items-center gap-2">
            {videos.length > 1 ? (
              <select aria-label="Vídeo" value={t.video} onChange={(e) => mudar((x) => { x.trechos[i].video = e.target.value })}
                className="h-8 w-[86px] rounded-lg border border-linha bg-painel2 px-1.5 text-[13px]">
                {videos.map((v) => <option key={v.id} value={v.id}>{v.id}</option>)}
              </select>
            ) : <span className="num w-6 text-[12px] text-texto3">{i + 1}.</span>}
            <CampoTempo rotulo="Início" valor={t.inicio} max={t.fim - 0.5} mudar={(s) => mudar((x) => { x.trechos[i].inicio = s })} />
            <span className="text-texto3">–</span>
            <CampoTempo rotulo="Fim" valor={t.fim} min={t.inicio + 0.5} max={maxDe(t.video)} mudar={(s) => mudar((x) => { x.trechos[i].fim = s })} />
            <span className="num flex-1 text-right text-[12px] text-texto2">{mmss(t.fim - t.inicio)}</span>
            <BotaoIcone icone={Trash2} rotulo="Apagar trecho" disabled={c.trechos.length <= 1} onClick={() => mudar((x) => { x.trechos.splice(i, 1) })} />
          </div>
        ))}
      </div>
      <button className="mt-2 flex items-center gap-1.5 text-[13px] text-violeta-claro hover:underline"
        onClick={() => mudar((x) => { const u = x.trechos[x.trechos.length - 1]; x.trechos.push({ video: u.video, inicio: u.fim + 1, fim: u.fim + 11 }) })}>
        <Plus className="h-3.5 w-3.5" />Adicionar trecho
      </button>
      <p className="mt-3 text-[12px] leading-[18px] text-texto3">Mudou tempos ou enquadramento? Clique em “Atualizar prévia” para ver como ficou.</p>
    </div>
  )
}

export const CartaoCorte = memo(function CartaoCorte({
  c, numero, loteId, videos, selecionado, longoMin, aoSelecionar, mudar, aoPrevia, conflitoHorario, mudouDesdePrevia,
}: {
  c: Corte
  numero: number
  loteId: string
  videos: VideoLote[]
  selecionado: boolean
  longoMin: number
  aoSelecionar: () => void
  mudar: (fn: (c: Corte) => void) => void
  aoPrevia: () => void
  conflitoHorario: boolean
  mudouDesdePrevia: boolean
}) {
  const [ajustes, setAjustes] = useState(false)
  const refAjustes = useFora<HTMLDivElement>(ajustes, () => setAjustes(false))
  const t0 = c.trechos[0]
  const tN = c.trechos[c.trechos.length - 1]
  const poster = t0 ? (urlMiniatura(loteId, t0.video, t0.inicio + 1) ?? videos.find((v) => v.id === t0.video)?.miniatura_url) : null
  const ehLongo = c.longo && c.duracao_estimada >= longoMin
  const longoCurto = c.longo && c.duracao_estimada < longoMin
  const cr = c.critica ? VEREDITO[c.critica.veredito] : null
  const ganchos = [...new Set([c.titulo_gancho, ...c.ganchos_alternativos])].filter(Boolean)
  const notas = `Gancho ${c.nota_gancho} · Arco ${c.nota_arco} · Emoção ${c.nota_emocao} · Entende sozinho ${c.nota_autonomia}`

  return (
    <article
      onClick={aoSelecionar}
      className={cx('relative rounded-card border bg-painel p-4 transition-[border-color,opacity]',
        selecionado ? 'border-violeta/70 shadow-[0_0_0_1px_#7C5CFF55]' : 'border-linha hover:border-linha2',
        !c.aprovado && 'opacity-[0.72]')}
    >
      <div className="flex gap-4">
        {/* prévia 9:16 */}
        <div className="relative w-[128px] shrink-0">
          <div className="relative aspect-[9/16] overflow-hidden rounded-xl border border-linha bg-black">
            <Video src={c.previa_estado === 'gerando' ? null : c.previa_url} poster={poster} controls={!!c.previa_url && c.previa_estado !== 'gerando'}
              className="h-full w-full object-cover" textoSem={c.previa_estado === 'erro' ? 'A prévia falhou' : c.previa_url ? undefined : 'Sem prévia'} />
            {c.previa_estado === 'gerando' && (
              <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 bg-black/70 text-[12px] text-white">
                <Loader2 className="h-5 w-5 animate-spin text-violeta-claro" />Gerando prévia…
              </div>
            )}
            <span className="num pointer-events-none absolute bottom-1.5 right-1.5 rounded bg-black/75 px-1.5 text-[11px] font-medium leading-[18px] text-white">{mmss(c.duracao_estimada)}</span>
          </div>
          <Botao tam="sm" variante={mudouDesdePrevia ? 'suave' : 'fantasma'} icone={RefreshCw} className="mt-2 w-full" disabled={c.previa_estado === 'gerando'}
            onClick={(e) => { e.stopPropagation(); aoPrevia() }} title="Gera de novo com os tempos e o enquadramento atuais (uns 15 s)">
            Atualizar prévia
          </Botao>
        </div>

        {/* conteúdo */}
        <div className="min-w-0 flex-1">
          <div className="flex items-start gap-3">
            <button type="button" role="checkbox" aria-checked={c.aprovado} aria-label={c.aprovado ? 'Selecionado para renderizar' : 'Não selecionado'}
              onClick={(e) => { e.stopPropagation(); mudar((x) => { x.aprovado = !x.aprovado }) }}
              className={cx('mt-0.5 flex h-[22px] w-[22px] shrink-0 items-center justify-center rounded-md border-2 transition-colors',
                c.aprovado ? 'border-violeta bg-violeta' : 'border-linha2 hover:border-texto3')}>
              {c.aprovado && <Check className="h-3.5 w-3.5 text-white" strokeWidth={3.2} />}
            </button>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px]">
                <span className="font-semibold text-violeta-claro">#{numero}</span>
                <button type="button" className="num flex items-center gap-1 text-texto2 hover:text-texto" title="Ir para este trecho no vídeo original"
                  onClick={(e) => { e.stopPropagation(); aoSelecionar() }}>
                  <Play className="h-3 w-3" />{t0 ? `${mmss2(t0.inicio)}–${mmss2(tN.fim)}` : '—'}
                </button>
                {c.trechos.length > 1 && <span className="text-texto3">{c.trechos.length} trechos</span>}
                {ehLongo && <Selo cor="violeta" titulo="Passa de 1 minuto com a tela final (monetização do TikTok)">+1 min</Selo>}
                {longoCurto && <Selo cor="amarelo" icone={AlertTriangle} titulo={`Era para ser longo, mas ficou com ${mmss(c.duracao_estimada)} depois de tirar as pausas. Precisa de ${Math.round(longoMin)} s.`}>Longo, mas {mmss(c.duracao_estimada)}</Selo>}
              </div>
            </div>
            <AnelNota nota={c.forca} titulo={`Potencial ${c.forca}/100 · ${notas}`} />
          </div>

          {/* gancho */}
          <label className="sr-only" htmlFor={`gancho-${c.id}`}>Gancho na tela</label>
          <input id={`gancho-${c.id}`} value={c.titulo_gancho} onClick={(e) => e.stopPropagation()}
            onChange={(e) => { const v = e.target.value; mudar((x) => { x.titulo_gancho = v }) }}
            className="mt-2.5 w-full rounded-lg border border-transparent bg-transparent px-2 py-1 -mx-2 text-[16px] font-semibold leading-6 text-texto outline-none hover:border-linha focus:border-violeta focus:bg-painel2" />
          {ganchos.length > 1 && (
            <div className="mt-1.5 flex flex-wrap gap-1.5" onClick={(e) => e.stopPropagation()}>
              {ganchos.filter((g) => g !== c.titulo_gancho).slice(0, 3).map((g) => (
                <button key={g} type="button" title="Usar este gancho"
                  onClick={() => mudar((x) => { x.ganchos_alternativos = [x.titulo_gancho, ...x.ganchos_alternativos.filter((a) => a !== g && a !== x.titulo_gancho)]; x.titulo_gancho = g })}
                  className="max-w-full truncate rounded-full border border-linha bg-painel2 px-2.5 py-0.5 text-[12px] text-texto2 hover:border-violeta/60 hover:text-texto">
                  {g}
                </button>
              ))}
            </div>
          )}

          {/* motivos */}
          <div className="mt-3 flex flex-wrap items-center gap-1.5">
            {c.etiquetas.map((e) => <Selo key={e} icone={Sparkles}>{e}</Selo>)}
            {cr && <Selo cor={cr.cor} icone={cr.icone} titulo={c.critica?.problemas.join('\n') || undefined}>{cr.texto}</Selo>}
          </div>
          {c.motivo && <p className="mt-2 text-[13px] leading-5 text-texto2">{c.motivo}</p>}
          {!!c.critica?.problemas.length && (
            <ul className="mt-1.5 space-y-0.5">
              {c.critica.problemas.map((p) => <li key={p} className="flex gap-1.5 text-[12px] leading-[18px] text-faixa/90"><AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" />{p}</li>)}
            </ul>
          )}
        </div>
      </div>

      {/* descrição e horário */}
      <div className="mt-4 grid grid-cols-[minmax(0,1fr)_auto] gap-3" onClick={(e) => e.stopPropagation()}>
        <div>
          <label className="rotulo" htmlFor={`desc-${c.id}`}>Descrição do post</label>
          <textarea id={`desc-${c.id}`} rows={2} value={c.descricao} onChange={(e) => { const v = e.target.value; mudar((x) => { x.descricao = v }) }}
            className="campo resize-y text-[13px] leading-5" />
        </div>
        <div className="w-[128px]">
          <label className="rotulo" htmlFor={`hor-${c.id}`}>Horário</label>
          <Selecao id={`hor-${c.id}`} value={c.horario} onChange={(e) => mudar((x) => { x.horario = e.target.value })}>
            {[...new Set([...HORARIOS, c.horario])].filter(Boolean).map((h) => <option key={h} value={h}>{h}</option>)}
          </Selecao>
          {conflitoHorario && <p className="mt-1 flex items-center gap-1 text-[11px] text-faixa"><Clock className="h-3 w-3" />Horário repetido</p>}
        </div>
      </div>
      <div className="relative mt-3 flex items-center justify-between border-t border-linha pt-3" onClick={(e) => e.stopPropagation()}>
        <span className="text-[12px] text-texto3">{MODOS.find((m) => m.id === c.modo)?.nome.split(' (')[0]}{c.tirar_pausas ? ' · sem pausas' : ''}{c.desfocar ? ' · desfoque' : ''}</span>
        <div ref={refAjustes}>
          <Botao tam="sm" variante={ajustes ? 'suave' : 'secundario'} icone={SlidersHorizontal} onClick={() => setAjustes((a) => !a)} aria-expanded={ajustes}>Mais ajustes</Botao>
          {ajustes && <MaisAjustes c={c} videos={videos} mudar={mudar} />}
        </div>
      </div>
    </article>
  )
})
