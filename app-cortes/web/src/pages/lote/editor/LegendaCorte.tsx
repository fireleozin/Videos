import { useEffect, useMemo, useRef, useState } from 'react'
import { useContaMudanca } from '../../../lib/sairSemSalvar'
import { AlertTriangle, Check, Eye, Pencil, RefreshCw, RotateCcw, Search, Volume2, X } from 'lucide-react'
import type { ItemOcultar, Trecho } from '../../../api/types'
import { apiLegenda } from '../../../api/legendaApi'
import type { LinhaLegenda, TrocaLegenda } from '../../../api/legendaApi'
import { urlQuadro } from '../../../api/editorApi'
import { Aviso, Botao, BotaoIcone, Segmentado, Selo } from '../../../components/ui'
import { useToast } from '../../../components/Toast'
import { cx, mmss } from '../../../lib/formato'
import { useCanais } from '../../../lib/contexto'
import { paresTrocados, salvarNoJeitoDeFalar } from '../../../lib/jeitoDeFalar'

/** O que a aba precisa do item (corte ou vídeo da edição completa). */
export interface ItemLegenda { trechos: Trecho[]; legenda_trocas?: TrocaLegenda[]; ocultar?: ItemOcultar[] }

const POR_PAGINA = 120
const VERSOES = [
  { valor: 'ambas' as const, rotulo: 'As duas versões' },
  { valor: 'longa' as const, rotulo: 'Só a do YouTube' },
  { valor: 'curta' as const, rotulo: 'Só a curta' },
]
const semAcento = (s: string) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
const igual = (a: string, b: string) => a.trim().replace(/\s+/g, ' ') === b.trim().replace(/\s+/g, ' ')
// os palavrões que o app disfarça na legenda (a lista do motor; aqui só para a ideia de como fica)
const PALAVROES = new Set(['caralho', 'porra', 'puta', 'foda', 'fodeu', 'fudeu', 'fudido', 'fodido', 'fode', 'merda', 'buceta', 'viado',
  'carai', 'caraio', 'fuder', 'foder', 'fudendo', 'fodendo', 'krl', 'porr', 'cu'])
/** "porra," -> "p*rra," (a 1ª vogal depois da 1ª letra vira *), como a legenda do vídeo mostra */
function disfarcar(w: string): string {
  const m = /^([^\p{L}]*)([\p{L}]+)(.*)$/u.exec(w)
  if (!m || !PALAVROES.has(semAcento(m[2]))) return w
  const i = m[2].slice(1).search(/[aeiouáéíóúâêôãõ]/i)
  return m[1] + (i < 0 ? m[2] : m[2][0] + m[2].slice(1, i + 1) + '*' + m[2].slice(i + 2)) + m[3]
}

/** E1 (1.6.2): aba "Legenda". As frases da legenda com o tempo de cada palavra, sincronizadas com o player; trocar o
 *  texto de uma frase só neste vídeo (não mexe na transcrição nem no áudio) e, se quiser, ensinar a palavra ao canal. */
export function LegendaCorte({ item, loteId, mudar, tempo, ir, tocar, aoGerar, gerando, osDois, semOriginais }: {
  item: ItemLegenda
  loteId: string
  mudar: (fn: (x: ItemLegenda) => void) => void
  /** tempo do player (corte em sequência) */
  tempo: number
  ir: (tc: number) => void
  tocar: (de: number, ate: number) => void
  /** "Atualizar prévia" (a prévia com a legenda nova); sem ele, o botão é o do rodapé do editor */
  aoGerar?: () => void
  gerando?: boolean
  /** edição completa com "os dois" (YouTube + curta): a troca pode valer numa versão só */
  osDois?: boolean
  semOriginais?: boolean
}) {
  const toast = useToast()
  const [linhas, setLinhas] = useState<LinhaLegenda[] | null>(null)
  const [semFala, setSemFala] = useState(false)
  const [canal, setCanal] = useState('')
  const [erro, setErro] = useState<string | null>(null)
  const [editando, setEditando] = useState<string | null>(null)
  const [filtro, setFiltro] = useState('')
  const [limite, setLimite] = useState(POR_PAGINA)
  const [mudouDesdeGerar, setMudouDesdeGerar] = useState(false)
  const chave = JSON.stringify([item.trechos, item.legenda_trocas ?? [], (item.ocultar ?? []).filter((o) => o.acao === 'bipar')])
  useEffect(() => {
    let vivo = true
    const t = setTimeout(() => {
      apiLegenda.linhas(loteId, { trechos: item.trechos, legenda_trocas: item.legenda_trocas ?? [], ocultar: item.ocultar ?? [] })
        .then((r) => { if (vivo) { setLinhas(r.linhas); setSemFala(r.sem_transcricao); setCanal(r.canal || ''); setErro(null) } })
        .catch((e) => { if (vivo) setErro(e instanceof Error ? e.message : String(e)) })
    }, 250)
    return () => { vivo = false; clearTimeout(t) }
  }, [loteId, chave]) // eslint-disable-line react-hooks/exhaustive-deps

  const atual = useMemo(() => linhas?.findIndex((l) => tempo >= l.t_corte - 0.05 && tempo < l.t_corte + (l.fim - l.inicio) + 0.25) ?? -1, [linhas, tempo])
  const lista = useMemo(() => {
    if (!linhas) return []
    const f = semAcento(filtro.trim())
    return linhas.map((l, i) => ({ l, i })).filter(({ l }) => !f || semAcento(l.texto ?? l.original).includes(f) || semAcento(l.original).includes(f))
  }, [linhas, filtro])
  const nTrocas = (item.legenda_trocas ?? []).length
  const canais = useCanais()
  const emEdicao = editando ? linhas?.find((l) => l.id === editando) ?? null : null

  // a frase que está tocando fica à vista (sem pular a página enquanto a pessoa edita)
  const refLista = useRef<HTMLOListElement>(null)
  useEffect(() => {
    if (editando || atual < 0) return
    const el = refLista.current?.querySelector<HTMLElement>(`[data-i="${atual}"]`)
    const caixa = refLista.current
    if (el && caixa && (el.offsetTop < caixa.scrollTop || el.offsetTop > caixa.scrollTop + caixa.clientHeight - 60)) {
      caixa.scrollTo({ top: el.offsetTop - 40, behavior: 'smooth' })
    }
  }, [atual, editando])

  function salvar(l: LinhaLegenda, texto: string, versao: TrocaLegenda['versao'], jeito: boolean, sozinho = false) {
    if (sozinho) toast.ok(`A frase de ${mmss(l.t_corte)} que você estava corrigindo foi salva.`)
    const id = l.troca ?? `${l.video}@${l.inicio.toFixed(2)}`
    const volta = igual(texto, l.original) && (versao ?? 'ambas') === 'ambas'
    mudar((x) => {
      const outras = (x.legenda_trocas ?? []).filter((t) => t.id !== id)
      x.legenda_trocas = volta ? outras
        : [...outras, { id, video: l.video, inicio: l.inicio, fim: l.fim, texto: texto.trim(), original: l.original, versao: versao ?? 'ambas' }]
    })
    setEditando(null)
    setMudouDesdeGerar(true)
    if (jeito) {
      const pares = paresTrocados(l.original, texto) ?? []
      salvarNoJeitoDeFalar(canal, pares)
        .then(() => pares.length && toast.ok(`${pares.map((p) => `“${p.certa}”`).join(', ')} vai sair assim nas próximas legendas do canal (Configurações › Lote e regras › Jeito de falar).`))
        .catch((e) => toast.erro(e))
    }
  }
  function voltar(l: LinhaLegenda) {
    mudar((x) => { x.legenda_trocas = (x.legenda_trocas ?? []).filter((t) => t.id !== l.troca) })
    setEditando(null)
    setMudouDesdeGerar(true)
  }
  function porBipe(l: LinhaLegenda) {
    mudar((x) => {
      const novos: ItemOcultar[] = l.palavroes_sem_bipe.map((p) => ({ video: l.video, inicio: +(p.t - 0.04).toFixed(2), fim: +(p.fim + 0.04).toFixed(2),
        motivo: 'palavrao', acao: 'bipar', texto: p.w, manual: true }))
      x.ocultar = [...(x.ocultar ?? []), ...novos]
    })
    setMudouDesdeGerar(true)
    toast.ok('Bipe colocado. Ele entra no vídeo no “Atualizar prévia”.')
  }

  if (erro) return <Aviso tipo="erro" titulo="Não consegui ler a legenda deste corte">{erro}</Aviso>
  if (!linhas) return <p className="py-6 text-center text-[13px] text-texto3">Lendo a legenda…</p>
  if (!linhas.length) {
    return (
      <Aviso tipo="info" titulo={semFala ? 'Este vídeo ainda não tem a fala transcrita' : 'Nenhuma fala nos trechos deste corte'}>
        {semFala ? 'A legenda aparece aqui depois que o app ouve o vídeo (na análise do lote).' : 'Sem fala, a legenda fica vazia. Os outros ajustes continuam valendo.'}
      </Aviso>
    )
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <p className="min-w-0 flex-1 text-[13px] leading-5 text-texto2">
          Clique numa frase para ouvir. <span className="text-texto3">A troca vale só para este vídeo: a fala e os bipes continuam como estão.</span>
        </p>
        {nTrocas > 0 && <Selo cor="violeta" icone={Pencil}>{nTrocas === 1 ? '1 frase trocada' : `${nTrocas} frases trocadas`}</Selo>}
      </div>
      {linhas.length > 12 && (
        <label className="relative block">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-texto3" aria-hidden />
          <span className="sr-only">Procurar nesta legenda</span>
          <input value={filtro} onChange={(e) => { setFiltro(e.target.value); setLimite(POR_PAGINA) }} placeholder="Procurar nesta legenda"
            className="campo h-9 pl-8 text-[14px]" />
        </label>
      )}
      {/* a frase em edição fica FORA da lista que rola: o "Salvar" sempre à vista (telas baixas, 1093x614) */}
      {emEdicao && (
        <EditarFrase key={emEdicao.id} l={emEdicao} loteId={loteId} osDois={osDois} nomeCanal={canais.nomeDe(canal) || canal}
          fechar={() => setEditando(null)} salvar={salvar} voltar={voltar} />
      )}
      <ol ref={refLista} className={cx('relative space-y-1 overflow-y-auto pr-1', emEdicao ? 'max-h-[min(24vh,240px)]' : 'max-h-[min(52vh,520px)]')}
        aria-label="Frases da legenda">
        {lista.slice(0, limite).map(({ l, i }) => (
          <li key={l.id} data-i={i}>
            <Frase l={l} ativa={i === atual} editando={editando === l.id} tempo={tempo} aoOuvir={() => tocar(l.t_corte, l.t_corte + (l.fim - l.inicio) + 0.3)}
              aoEditar={() => { ir(l.t_corte); setEditando(l.id) }} aoBipe={() => porBipe(l)} />
          </li>
        ))}
        {!lista.length && <li className="py-4 text-center text-[13px] text-texto3">Nenhuma frase com “{filtro}”.</li>}
      </ol>
      {lista.length > limite && (
        <Botao tam="sm" variante="fantasma" onClick={() => setLimite((n) => n + POR_PAGINA)}>Mostrar mais {Math.min(POR_PAGINA, lista.length - limite)} frases</Botao>
      )}
      {mudouDesdeGerar && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-primario-borda/50 bg-primario-fundo px-3 py-2" role="status">
          <span className="text-[13px] text-texto2">Salvo. A legenda nova aparece no vídeo depois de “Atualizar prévia”.</span>
          {aoGerar && <Botao tam="sm" variante="primario" icone={RefreshCw} disabled={semOriginais} carregando={gerando}
            onClick={() => { setMudouDesdeGerar(false); aoGerar() }} title="Gera a prévia com a legenda nova">Atualizar prévia</Botao>}
        </div>
      )}
    </div>
  )
}

function Frase({ l, ativa, editando, tempo, aoOuvir, aoEditar, aoBipe }: {
  l: LinhaLegenda; ativa: boolean; editando?: boolean; tempo: number; aoOuvir: () => void; aoEditar: () => void; aoBipe: () => void
}) {
  // palavra que está sendo dita agora (no tempo do vídeo de origem)
  const s = l.inicio + (tempo - l.t_corte)
  const ws = l.troca ? l.novas : l.palavras
  return (
    <div className={cx('group rounded-lg border px-2.5 py-1.5 transition-colors', editando ? 'border-dashed border-primario-borda/70' : ativa ? 'border-primario-borda/60 bg-primario-fundo' : 'border-transparent hover:bg-painel2')}>
      <div className="flex items-start gap-2">
        <button type="button" onClick={aoOuvir} className="min-w-0 flex-1 text-left" title="Ouvir esta frase">
          <span className="num mr-2 text-[12px] text-texto3">{mmss(l.t_corte)}</span>
          {ws.length ? ws.map((w, k) => (
            <span key={k} className={cx('text-[14px] leading-6', ativa && s >= w.t && s < w.fim + 0.05 ? 'font-semibold text-texto' : 'text-texto2')}>{w.w}{k < ws.length - 1 ? ' ' : ''}</span>
          )) : <span className="text-[14px] italic text-texto3">(frase tirada da legenda)</span>}
        </button>
        <span className="flex shrink-0 items-center gap-1">
          {l.bipe && <Selo icone={Volume2} titulo="O áudio desta frase tem bipe">bipe</Selo>}
          {l.troca && <Selo cor="violeta" titulo={`Antes: ${l.original}`}>trocada{l.versao !== 'ambas' ? (l.versao === 'longa' ? ' · YouTube' : ' · curta') : ''}</Selo>}
          {editando ? <Selo cor="violeta" icone={Pencil}>corrigindo</Selo> : <BotaoIcone icone={Pencil} rotulo="Corrigir o texto desta frase" onClick={aoEditar} />}
        </span>
      </div>
      {l.troca && l.palavroes_sem_bipe.length > 0 && (
        <div className="mt-1 flex flex-wrap items-center gap-2 rounded-md bg-atencao/[0.08] px-2 py-1 text-[12px] text-texto2">
          <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-atencao" aria-hidden />
          <span className="min-w-0 flex-1">O áudio não tem bipe em {l.palavroes_sem_bipe.map((p) => `“${p.w.toUpperCase()}”`).join(', ')}. A legenda já sai disfarçada.</span>
          <Botao tam="sm" variante="secundario" icone={Volume2} onClick={aoBipe}>Pôr o bipe</Botao>
        </div>
      )}
      {l.sumiu && <p className="mt-1 text-[12px] text-atencao">A fala deste trecho mudou desde a troca. Confira ou volte ao original.</p>}
    </div>
  )
}

function EditarFrase({ l, loteId, osDois, nomeCanal, fechar, salvar, voltar }: {
  l: LinhaLegenda; loteId: string; osDois?: boolean; nomeCanal: string
  fechar: () => void
  salvar: (l: LinhaLegenda, texto: string, versao: TrocaLegenda['versao'], jeito: boolean, sozinho?: boolean) => void
  voltar: (l: LinhaLegenda) => void
}) {
  const [texto, setTexto] = useState(l.texto ?? l.original)
  const [versao, setVersao] = useState<NonNullable<TrocaLegenda['versao']>>(l.versao ?? 'ambas')
  const [jeito, setJeito] = useState(false)
  const pares = paresTrocados(l.original, texto)
  const podeJeito = !!pares && pares.length > 0 && pares.length <= 3
  const nAntes = l.original.split(/\s+/).filter(Boolean).length
  const nDepois = texto.split(/\s+/).filter(Boolean).length
  const tirouPalavrao = l.bipe && !/\*/.test(texto) && /\*/.test(l.original)
  const ref = useRef<HTMLTextAreaElement>(null)
  const caixa = useRef<HTMLDivElement>(null)
  const [verQuadro, setVerQuadro] = useState(false)
  useEffect(() => {
    ref.current?.focus({ preventScroll: true })
    ref.current?.select()
    caixa.current?.scrollIntoView({ block: 'nearest' })
  }, [])
  const mudou = !igual(texto, l.texto ?? l.original) || versao !== (l.versao ?? 'ambas')
  useContaMudanca(!!mudou)
  // fechou o editor (Pronto, X, outra aba) com a frase mudada e sem salvar: salva sozinho (como o resto do editor)
  const terminou = useRef(false)
  const atual = useRef({ mudou, texto, versao, jeito: jeito && podeJeito })
  atual.current = { mudou, texto, versao, jeito: jeito && podeJeito }
  useEffect(() => () => {
    const a = atual.current
    if (!terminou.current && a.mudou) salvar(l, a.texto, a.versao, a.jeito, true)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps
  const ok = () => { terminou.current = true; salvar(l, texto, versao, jeito && podeJeito) }
  const cancelar = () => { terminou.current = true; fechar() }

  return (
    <div ref={caixa} className="scroll-mt-2 rounded-xl border border-primario-borda/60 bg-painel2/60 p-3">
      <div className="mb-1.5 flex items-baseline justify-between gap-2">
        <label htmlFor={`leg-${l.id}`} className="text-[13px] font-medium text-texto">Texto da legenda em {mmss(l.t_corte)}</label>
        <span className="text-[12px] text-texto3">Antes: “{l.original}”</span>
      </div>
      <textarea id={`leg-${l.id}`} ref={ref} value={texto} rows={2} maxLength={300} onChange={(e) => setTexto(e.target.value)}
        onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); if (mudou) ok() } if (e.key === 'Escape') { e.stopPropagation(); e.nativeEvent.stopImmediatePropagation(); cancelar() } }}
        className="campo min-h-[60px] resize-y py-2 text-[15px] leading-6" placeholder="Deixe vazio para tirar esta frase da legenda (o áudio fica)" />
      <div className="mt-2.5 flex flex-wrap items-center justify-end gap-2">
        {l.troca && <Botao tam="sm" variante="fantasma" icone={RotateCcw} onClick={() => { terminou.current = true; voltar(l) }} className="mr-auto">Voltar ao original</Botao>}
        <Botao tam="sm" variante="fantasma" icone={Eye} onClick={() => setVerQuadro((v) => !v)} aria-expanded={verQuadro}
          className={l.troca ? undefined : 'mr-auto'}>{verQuadro ? 'Esconder a ideia' : 'Ver como fica'}</Botao>
        <Botao tam="sm" variante="fantasma" icone={X} onClick={cancelar}>Cancelar</Botao>
        <Botao tam="sm" variante="primario" icone={Check} disabled={!mudou} onClick={ok}>Salvar a frase</Botao>
      </div>
      {verQuadro && <PreviaQuadro loteId={loteId} video={l.video} t={l.inicio + Math.min(0.4, (l.fim - l.inicio) / 2)} texto={texto} />}
      <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">
        {nDepois === nAntes ? 'Mesmo número de palavras: cada uma aparece na hora em que é dita.'
          : nDepois ? 'Número de palavras diferente: o app divide o tempo da frase entre elas.' : 'Sem texto, a frase sai da legenda.'}
        {' '}Palavrão sai disfarçado (C*RALHO).
      </p>
      {tirouPalavrao && <p className="mt-1 text-[12px] text-atencao">O bipe do áudio continua nesta frase. Para tirar o bipe, use “Tirar bipe” na revisão do corte.</p>}
      {osDois && (
        <div className="mt-2">
          <span className="mb-1 block text-[12px] text-texto2">Esta troca vale para</span>
          <Segmentado tam="sm" valor={versao} mudar={setVersao} opcoes={VERSOES} />
        </div>
      )}
      <label className={cx('mt-2 flex items-start gap-2 text-[13px]', podeJeito ? 'text-texto' : 'text-texto3')}>
        <input type="checkbox" className="mt-0.5 h-4 w-4 accent-[rgb(var(--primario))]" disabled={!podeJeito} checked={jeito && podeJeito}
          onChange={(e) => setJeito(e.target.checked)} />
        <span>
          Salvar também no jeito de falar do canal <span className="font-medium">{nomeCanal}</span>
          <span className="block text-[12px] text-texto3">
            {podeJeito ? pares!.map((p) => `${p.errada} = ${p.certa}`).join(' · ') + ' (vale nos próximos vídeos só deste canal)'
              : pares === null ? 'Só dá quando a frase tem o mesmo número de palavras (troca palavra por palavra).' : 'Troque uma palavra para ensinar ao canal.'}
          </span>
        </span>
      </label>
    </div>
  )
}

/** Só uma ideia de como fica: o quadro do vídeo com o texto por cima (o vídeo de verdade sai no "Atualizar prévia"). */
function PreviaQuadro({ loteId, video, t, texto }: { loteId: string; video: string; t: number; texto: string }) {
  const [falhou, setFalhou] = useState(false)
  const todas = texto.trim().split(/\s+/).filter(Boolean)
  const palavras = todas.slice(0, 3).map(disfarcar).join(' ').toUpperCase()
  if (falhou) return null
  return (
    <div className="relative mt-2 aspect-video w-full max-w-[320px] overflow-hidden rounded-lg bg-black">
      <img src={urlQuadro(loteId, video, t, 640)} alt="" className="h-full w-full object-cover opacity-90" onError={() => setFalhou(true)} />
      {palavras && (
        <span className="absolute inset-x-2 bottom-[22%] text-center text-[18px] font-extrabold leading-tight text-white"
          style={{ textShadow: '0 0 3px #000, 0 2px 6px rgba(0,0,0,.8)' }}>
          {palavras}{todas.length > 3 ? '…' : ''}
        </span>
      )}
      <span className="absolute left-1.5 top-1.5 rounded bg-black/70 px-1.5 text-[11px] leading-[18px] text-white">ideia de como fica</span>
    </div>
  )
}
