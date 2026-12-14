import { memo, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import {
  AlertTriangle, ChevronDown, CircleCheck, CircleSlash, Clock, Loader2, Maximize2, Play, Plus, RefreshCw, Replace, SlidersHorizontal, Sparkles,
  Timer, Trash2, Wrench,
} from 'lucide-react'
import type { Corte, Enquadramento, VideoLote } from '../../api/types'
import { urlMiniatura } from '../../api/client'
import { Botao, BotaoIcone, Interruptor, NotaPalavra, Selecao, Selo, corNota } from '../../components/ui'
import { Miniatura } from '../../components/Midia'
import { useHorarios } from '../../lib/contexto'
import { cx, mmss, mmss2 } from '../../lib/formato'
import { useFora } from '../../lib/hooks'
import { CampoTempo } from './CampoTempo'

export const MODOS: { id: Enquadramento; nome: string }[] = [
  { id: 'auto', nome: 'Automático (segue os rostos)' },
  { id: 'rosto', nome: 'Rosto (recorte seguindo o rosto)' },
  { id: 'duplo', nome: 'Dois rostos (empilhado)' },
  { id: 'cinema', nome: 'Vídeo inteiro com fundo desfocado' },
]

const VEREDITO = {
  aprovar: { cor: 'verde' as const, texto: 'Revisor aprovou', icone: CircleCheck },
  ajustar: { cor: 'amarelo' as const, texto: 'Revisor ajustou', icone: Wrench },
  rejeitar: { cor: 'vermelho' as const, texto: 'Revisor sugere descartar', icone: CircleSlash },
}

/** As 4 notas, com nomes que um leigo entende. */
const NOTAS: [string, keyof Pick<Corte, 'nota_gancho' | 'nota_arco' | 'nota_emocao' | 'nota_autonomia'>, string][] = [
  ['Gancho', 'nota_gancho', 'Prende nos primeiros segundos'],
  ['Começo, meio e fim', 'nota_arco', 'A história fecha dentro do corte'],
  ['Emoção', 'nota_emocao', 'Risada, susto, tensão ou surpresa'],
  ['Entende sem contexto', 'nota_autonomia', 'Quem nunca viu o canal entende'],
]

/** Aviso do cartão: uma frase e, quando dá, um botão que resolve. */
function AvisoCorte({ texto, acao, titulo }: { texto: string; acao?: { rotulo: string; fazer: () => void }; titulo?: string }) {
  return (
    <div className="flex items-center gap-2 rounded-lg border border-atencao/25 bg-atencao/[0.06] py-1 pl-2.5 pr-1 text-[13px] leading-5" title={titulo}>
      <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-atencao" />
      <span className="min-w-0 flex-1 text-texto">{texto}</span>
      {acao && <Botao tam="sm" variante="fantasma" className="text-texto underline-offset-2 hover:underline" onClick={(e) => { e.stopPropagation(); acao.fazer() }}>{acao.rotulo}</Botao>}
    </div>
  )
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
                className="h-8 w-[92px] rounded-lg border border-contorno bg-painel2 px-1.5 text-[13px]">
                {videos.map((v, j) => <option key={v.id} value={v.id}>Vídeo {j + 1}</option>)}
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
      <button className="mt-2 flex items-center gap-1.5 text-[13px] text-primario-claro hover:underline"
        onClick={() => mudar((x) => { const u = x.trechos[x.trechos.length - 1]; x.trechos.push({ video: u.video, inicio: u.fim + 1, fim: u.fim + 11 }) })}>
        <Plus className="h-3.5 w-3.5" />Adicionar trecho
      </button>
      <p className="mt-3 text-[12px] leading-[18px] text-texto3">Mudou tempos ou enquadramento? Clique em “Atualizar prévia” para ver como ficou.</p>
    </div>
  )
}

/** Quebra o gancho em linhas como na tela (caixa de título ≈ 20 letras por linha no 9:16). */
const LETRAS_POR_LINHA = 20
function linhasNaTela(t: string): number {
  const palavras = t.trim().split(/\s+/).filter(Boolean)
  if (!palavras.length) return 0
  let linhas = 1
  let atual = 0
  for (const p of palavras) {
    const n = atual ? atual + 1 + p.length : p.length
    if (n > LETRAS_POR_LINHA && atual) { linhas++; atual = p.length } else atual = n
  }
  return linhas
}

function CampoGancho({ id, valor, mudar }: { id: string; valor: string; mudar: (v: string) => void }) {
  const ref = useRef<HTMLTextAreaElement>(null)
  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${el.scrollHeight + 2}px`
  }, [valor])
  const linhas = linhasNaTela(valor)
  const cortado = /(…|\.\.\.|,)\s*$/.test(valor.trim())
  return (
    <div onClick={(e) => e.stopPropagation()}>
      <div className="flex items-baseline justify-between gap-2">
        <label className="rotulo mb-1" htmlFor={id}>Gancho na tela</label>
        <span className={cx('flex items-center gap-1 text-[12px]', linhas > 2 ? 'text-atencao' : 'text-texto3')}
          title="A caixa amarela no topo do vídeo mostra umas 20 letras por linha. Até 2 linhas lê-se num relance.">
          {linhas > 2 && <AlertTriangle className="h-3 w-3 shrink-0" />}
          {linhas <= 2 ? `cabe em ${linhas || 1} ${linhas === 2 ? 'linhas' : 'linha'}` : `${linhas} linhas na tela · encurte`}
        </span>
      </div>
      <textarea ref={ref} id={id} rows={1} value={valor} onChange={(e) => mudar(e.target.value.replace(/\n/g, ' '))}
        className="campo resize-none overflow-hidden py-2 text-[16px] font-semibold leading-6" />
      {cortado && (
        <p className="mt-1 flex items-center gap-1.5 text-[12px] text-atencao">
          <AlertTriangle className="h-3 w-3 shrink-0" />O gancho termina no meio da frase. Complete ou corte numa palavra forte.
        </p>
      )}
    </div>
  )
}

/** Como a interface chama um corte: pelo horário de postagem (o id interno não diz nada à usuária). */
export const rotuloCorte = (c: Corte, n: number) => c.horario || `Corte ${n}`

export const CartaoCorte = memo(function CartaoCorte({
  c, numero, loteId, videos, selecionado, longoMin, aoSelecionar, mudar, aoPrevia, aoAssistir, semOriginais, trocarPor, aoTrocar, conflitoHorario, mudouDesdePrevia,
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
  /** Toca a prévia grande no player da esquerda. */
  aoAssistir: () => void
  /** Os originais foram apagados pela limpeza: sem prévias novas. */
  semOriginais?: boolean
  /** Só nas reservas: os cortes marcados que ela pode substituir. */
  trocarPor?: { id: string; rotulo: string }[]
  aoTrocar?: (id: string) => void
  conflitoHorario: boolean
  mudouDesdePrevia: boolean
}) {
  const horarios = useHorarios()
  const [ajustes, setAjustes] = useState(false)
  const [trocando, setTrocando] = useState(false)
  const [posMenu, setPosMenu] = useState<{ left: number; top?: number; bottom?: number } | null>(null)
  useEffect(() => {
    if (!trocando) return
    const fechar = () => setTrocando(false)
    window.addEventListener('scroll', fechar, true)
    window.addEventListener('resize', fechar)
    return () => { window.removeEventListener('scroll', fechar, true); window.removeEventListener('resize', fechar) }
  }, [trocando])
  const refTroca = useFora<HTMLDivElement>(trocando, () => setTrocando(false))
  const refAjustes = useFora<HTMLDivElement>(ajustes, () => setAjustes(false))
  const t0 = c.trechos[0]
  const tN = c.trechos[c.trechos.length - 1]
  const poster = t0 ? (urlMiniatura(loteId, t0.video, t0.inicio + 1) ?? videos.find((v) => v.id === t0.video)?.miniatura_url) : null
  const longoCurto = c.alerta_longo ?? (c.longo && c.duracao_estimada < longoMin)
  const ehLongo = c.longo && !longoCurto
  const cr = c.critica ? VEREDITO[c.critica.veredito] : null
  const ganchos = [...new Set([c.titulo_gancho, ...c.ganchos_alternativos])].filter(Boolean)
  const notas = NOTAS.map(([r, k]) => `${r} ${c[k]}`).join(' · ')
  // avisos viram frases com ação (o que fazer), não etiquetas soltas
  const avisos: { chave: string; texto: string; acao?: { rotulo: string; fazer: () => void }; titulo?: string }[] = []
  if (longoCurto) avisos.push({
    chave: 'longo', texto: `Tem ${mmss(c.duracao_estimada)}; precisa de ${mmss(longoMin)} para monetizar no TikTok.`,
    titulo: 'Conta depois de tirar as pausas. Aumente o fim do trecho (sem encher linguiça) ou use outro corte longo.',
    acao: { rotulo: 'Aumentar o fim', fazer: () => { setAjustes(true); setTimeout(() => refAjustes.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }), 60) } },
  })
  if (c.critica?.veredito === 'rejeitar' && c.aprovado && !trocarPor) avisos.push({
    chave: 'revisor', texto: `O revisor sugere descartar${c.critica.problemas[0] ? `: ${c.critica.problemas[0].replace(/\.$/, '')}` : ''}.`,
    acao: { rotulo: 'Não usar', fazer: () => mudar((x) => { x.aprovado = false }) },
  })
  if (conflitoHorario) avisos.push({ chave: 'horario', texto: `Outro corte também está às ${c.horario}. Escolha outro horário abaixo.` })

  return (
    <article aria-label={`Corte ${numero}${c.horario ? `, ${c.horario}` : ""}`}
      onClick={aoSelecionar}
      className={cx('relative rounded-card border bg-painel p-4 transition-[border-color,opacity]',
        selecionado ? 'border-white/35 shadow-[0_0_0_1px_#ffffff22]' : 'border-linha hover:border-linha2',
        !c.aprovado && 'opacity-[0.72]')}
    >
      <div className="flex gap-4">
        {/* prévia 9:16 */}
        <div className="relative w-[156px] shrink-0">
          <button type="button" onClick={(e) => { e.stopPropagation(); aoAssistir() }}
            title={c.previa_url ? 'Assistir a prévia grande' : 'Ainda sem prévia: clique em “Atualizar prévia”'}
            className="group/prev relative block aspect-[9/16] w-full overflow-hidden rounded-xl border border-linha bg-black">
            {c.previa_url && c.previa_estado !== 'gerando'
              ? <video src={`${c.previa_url}#t=0.8`} poster={poster ?? undefined} preload="metadata" muted playsInline className="h-full w-full object-cover" />
              : <Miniatura src={poster} vertical className="h-full w-full opacity-80" />}
            {c.previa_url && c.previa_estado !== 'gerando' && (
              <span className="absolute inset-0 flex items-center justify-center bg-black/10 transition-colors group-hover/prev:bg-black/35">
                <span className="flex h-11 w-11 items-center justify-center rounded-full bg-white/90 text-black shadow-lg transition-transform group-hover/prev:scale-110">
                  <Play className="ml-0.5 h-5 w-5" fill="currentColor" />
                </span>
              </span>
            )}
            {c.previa_url && c.previa_estado !== 'gerando' && (
              <span className="pointer-events-none absolute left-1.5 top-1.5 flex items-center gap-1 rounded bg-black/70 px-1.5 text-[12px] leading-[18px] text-white opacity-0 transition-opacity group-hover/prev:opacity-100">
                <Maximize2 className="h-3 w-3" />Ver grande
              </span>
            )}
            {!c.previa_url && c.previa_estado !== 'gerando' && (
              <span className="pointer-events-none absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/85 to-transparent px-2 pb-2 pt-6 text-center text-[12px] text-white/80">
                {c.previa_estado === 'erro' ? 'A prévia falhou' : 'Sem prévia ainda'}
              </span>
            )}
            {c.previa_estado === 'gerando' && (
              <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 bg-black/70 text-[12px] text-white">
                <Loader2 className="h-5 w-5 animate-spin text-primario-claro" />Gerando prévia…
              </div>
            )}
            {c.previa_url && <span className="num pointer-events-none absolute bottom-1.5 right-1.5 rounded bg-black/75 px-1.5 text-[12px] font-medium leading-[18px] text-white">{mmss(c.duracao_estimada)}</span>}
          </button>
          <Botao tam="sm" variante={mudouDesdePrevia ? 'suave' : 'fantasma'} icone={RefreshCw} className="mt-2 w-full" disabled={c.previa_estado === 'gerando' || semOriginais}
            onClick={(e) => { e.stopPropagation(); aoPrevia() }} title={semOriginais ? 'Os vídeos originais deste lote já foram apagados para liberar espaço.' : 'Gera de novo com os tempos e o enquadramento atuais (uns 15 s)'}>
            Atualizar prévia
          </Botao>
        </div>

        {/* conteúdo */}
        <div className="min-w-0 flex-1">
          <div className="flex items-start gap-3">
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-x-2 gap-y-1.5 text-[13px]">
                {trocarPor && aoTrocar ? (
                  <div ref={refTroca} className="relative" onClick={(e) => e.stopPropagation()}>
                    <Botao tam="sm" variante="suave" icone={Replace} aria-expanded={trocando}
                      onClick={(e) => {
                        // o menu vai para o <body> (acima do rodapé fixo) e abre para cima quando falta espaço embaixo
                        const r = e.currentTarget.getBoundingClientRect()
                        const alturaMenu = 60 + (trocarPor?.length ?? 1) * 38
                        const baixo = window.innerHeight - r.bottom
                        setPosMenu(baixo < alturaMenu + 90 ? { left: r.left, bottom: window.innerHeight - r.top + 6 } : { left: r.left, top: r.bottom + 6 })
                        setTrocando((t) => !t)
                      }}>Usar no lugar de…</Botao>
                    {trocando && posMenu && createPortal(
                      <div className="fixed z-[55] w-[320px] animate-entra rounded-xl border border-linha2 bg-painel p-1.5 shadow-flutua" role="menu"
                        style={posMenu} onMouseDown={(e) => e.nativeEvent.stopPropagation()}>
                        <div className="px-2.5 pb-1.5 pt-1 text-[12px] text-texto3">Trocar por esta reserva:</div>
                        {trocarPor.length === 0 && <div className="px-2.5 py-2 text-[13px] text-texto3">Nenhum corte marcado para postar.</div>}
                        {trocarPor.map((o) => (
                          <button key={o.id} type="button" role="menuitem" onClick={() => { setTrocando(false); aoTrocar(o.id) }}
                            className="block w-full truncate rounded-lg px-2.5 py-2 text-left text-[13px] text-texto hover:bg-painel2">{o.rotulo}</button>
                        ))}
                      </div>, document.body,
                    )}
                  </div>
                ) : (
                  <label className={cx('flex h-8 cursor-pointer items-center gap-2.5 whitespace-nowrap pr-1 text-[14px] font-medium', c.aprovado ? 'text-texto' : 'text-texto2')}
                    onClick={(e) => e.stopPropagation()}
                    title={c.aprovado ? 'Este corte vira vídeo ao clicar em “Gerar”. Desligue para deixar de fora.' : 'Fica de fora. Ligue para incluir.'}>
                    <Interruptor ligado={c.aprovado} mudar={(v) => mudar((x) => { x.aprovado = v })} />
                    Usar este corte
                  </label>
                )}
                <button type="button" className="num flex h-8 items-center gap-1 whitespace-nowrap rounded-md px-1 text-texto2 hover:bg-painel2 hover:text-texto" title="Ir para este trecho no vídeo original"
                  onClick={(e) => { e.stopPropagation(); aoSelecionar() }}>
                  <Play className="h-3 w-3" />{t0 ? `${videos.length > 1 ? `Vídeo ${videos.findIndex((v) => v.id === t0.video) + 1} · ` : ''}${mmss2(t0.inicio)}–${mmss2(tN.fim)}` : '—'}
                </button>
                {c.trechos.length > 1 && <span className="whitespace-nowrap text-texto3">{c.trechos.length} trechos</span>}
                {ehLongo && <Selo cor="verde" icone={Timer} titulo="Passa de 1 minuto (monetização do TikTok)">mais de 1 min</Selo>}
              </div>
            </div>
            <NotaPalavra nota={c.forca} className="shrink-0" titulo={`Nota geral do revisor (serve para ordenar, não garante visualizações). ${notas}`} />
          </div>
          {avisos.length > 0 && (
            <div className="mt-2.5 space-y-1.5">
              {avisos.map((a) => <AvisoCorte key={a.chave} texto={a.texto} acao={a.acao} titulo={a.titulo} />)}
            </div>
          )}

          {/* gancho */}
          <div className="mt-3">
            <CampoGancho id={`gancho-${c.id}`} valor={c.titulo_gancho} mudar={(v) => mudar((x) => { x.titulo_gancho = v })} />
          </div>
          <details className="group/det mt-2.5" onClick={(e) => e.stopPropagation()}>
            <summary className="flex cursor-pointer list-none items-center gap-1.5 text-[13px] text-texto2 hover:text-texto [&::-webkit-details-marker]:hidden">
              <ChevronDown className="h-4 w-4 transition-transform group-open/det:rotate-180" />Detalhes
              <span className="truncate text-[13px] text-texto3">· {['notas', ganchos.length > 1 && `${ganchos.length - 1} ${ganchos.length - 1 === 1 ? 'outro gancho' : 'outros ganchos'}`, 'motivo'].filter(Boolean).join(' · ')}</span>
            </summary>
            <div className="mt-2.5">
          <div className="mb-3 grid grid-cols-2 gap-x-5 gap-y-2.5" aria-label={`Notas: ${notas}`}>
            {NOTAS.map(([r, k, dica]) => (
              <div key={k} title={`${dica}: ${c[k]} de 100`}>
                <div className="flex items-baseline justify-between gap-2 text-[13px] leading-5"><span className="truncate text-texto2">{r}</span><span className="num font-medium text-texto">{c[k]}</span></div>
                <span className="mt-1 block h-1.5 w-full overflow-hidden rounded-full bg-painel3"><span className="block h-full rounded-full" style={{ width: `${c[k]}%`, background: corNota(c[k]) }} /></span>
              </div>
            ))}
          </div>
          {ganchos.length > 1 && (
            <div onClick={(e) => e.stopPropagation()}>
              <span className="mb-1.5 block text-[13px] text-texto3">Trocar o gancho por:</span>
              <div className="flex flex-wrap gap-1.5">
              {ganchos.filter((g) => g !== c.titulo_gancho).slice(0, 3).map((g) => (
                <button key={g} type="button" title="Usar este gancho no lugar do atual"
                  onClick={() => mudar((x) => { x.ganchos_alternativos = [x.titulo_gancho, ...x.ganchos_alternativos.filter((a) => a !== g && a !== x.titulo_gancho)]; x.titulo_gancho = g })}
                  className="flex max-w-full items-center gap-1 truncate rounded-lg border border-dashed border-linha2 px-2 py-0.5 text-[12px] text-texto2 hover:border-primario-borda hover:bg-primario-fundo hover:text-texto">
                  <RefreshCw className="h-3 w-3 shrink-0" /><span className="truncate">{g}</span>
                </button>
              ))}
              </div>
            </div>
          )}

          {/* motivos */}
          <div className={ganchos.length > 1 ? 'mt-3' : ''}>
            <span className="mb-1.5 block text-[13px] text-texto3">Por que foi escolhido:</span>
            <div className="flex flex-wrap gap-1.5">
              {c.etiquetas.map((e) => <Selo key={e} icone={Sparkles}>{e}</Selo>)}
              {cr && <Selo cor={cr.cor} icone={cr.icone} titulo={c.critica?.problemas.join('\n') || undefined}>{cr.texto}</Selo>}
            </div>
          </div>
          {c.motivo && <p className="mt-2 text-[13px] leading-5 text-texto2">{c.motivo}</p>}
          {!!c.critica?.problemas.length && (
            <ul className="mt-1.5 space-y-0.5">
              {c.critica.problemas.map((p) => <li key={p} className="flex gap-1.5 text-[13px] leading-5 text-texto2"><AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-atencao" />{p}</li>)}
            </ul>
          )}
            </div>
          </details>
        </div>
      </div>

      {/* descrição e horário */}
      <div className="mt-4 grid grid-cols-[minmax(0,1fr)_auto] gap-3" onClick={(e) => e.stopPropagation()}>
        <div>
          <label className="rotulo" htmlFor={`desc-${c.id}`}>Descrição do post</label>
          <textarea id={`desc-${c.id}`} rows={2} value={c.descricao} placeholder="Escreva a descrição do post" onChange={(e) => { const v = e.target.value; mudar((x) => { x.descricao = v }) }}
            className="campo resize-y text-[13px] leading-5" />
        </div>
        <div className="w-[144px]">
          <label className="rotulo" htmlFor={`hor-${c.id}`}>Horário</label>
          <Selecao id={`hor-${c.id}`} value={c.horario ?? ''} onChange={(e) => mudar((x) => { x.horario = e.target.value })}>
            {!c.horario && <option value="">Sem horário</option>}
            {[...new Set([...horarios, c.horario])].filter(Boolean).map((h) => <option key={h} value={h}>{h}</option>)}
          </Selecao>
          {conflitoHorario && <p className="mt-1 flex items-center gap-1 text-[12px] text-atencao"><Clock className="h-3 w-3" />Repetido</p>}
        </div>
      </div>
      <div className="relative mt-3 flex items-center justify-between border-t border-linha pt-3" onClick={(e) => e.stopPropagation()}>
        <div className="min-w-0">
          <label className="flex cursor-pointer items-center gap-2 whitespace-nowrap text-[13px] text-texto2" title="Borra os rostos dos passageiros neste corte">
            <Interruptor ligado={c.desfocar} mudar={(v) => mudar((x) => { x.desfocar = v })} />Desfocar passageiros
          </label>
          <div className="mt-1 truncate text-[12px] text-texto3">{MODOS.find((m) => m.id === c.modo)?.nome.split(' (')[0]}{c.tirar_pausas ? ' · sem pausas' : ''}</div>
        </div>
        <div ref={refAjustes}>
          <Botao tam="sm" variante={ajustes ? 'suave' : 'secundario'} icone={SlidersHorizontal} onClick={() => setAjustes((a) => !a)} aria-expanded={ajustes}>Mais ajustes</Botao>
          {ajustes && <MaisAjustes c={c} videos={videos} mudar={mudar} />}
        </div>
      </div>
    </article>
  )
})
