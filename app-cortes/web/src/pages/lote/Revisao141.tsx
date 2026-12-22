// 1.4.1 na revisão: P2 (conferir os valores em R$), P6 (pergunta do resultado), P7 (vídeos agrupados por câmera e hora),
// P9 (prévia do meme) e o "Pedido para este vídeo" com "Refazer com outro pedido".
import { useEffect, useMemo, useState } from 'react'
import { Camera, CircleDollarSign, HelpCircle, MessageSquareText, Pencil, Play, RotateCcw, Smartphone, Sparkles, Undo2, X } from 'lucide-react'
import { api } from '../../api/client'
import { apiDia } from '../../api/diaADia'
import type { ValorOuvido } from '../../api/diaADia'
import type { AjusteDinheiro, Corte, Meme, VideoLote } from '../../api/types'
import { useToast } from '../../components/Toast'
import { CampoPedido, EXEMPLOS_PEDIDO_EDICAO } from '../../components/CampoPedido'
import { Aviso, Botao, Interruptor, Modal, Selo } from '../../components/ui'
import { cx, mmss, mmss2 } from '../../lib/formato'

// ------------------------------------------------------------------ P2: valores em R$
/** "1008,5" / "1.008,50" / "R$ 412" -> "R$ 1.008,50" (o mesmo formato do pop-up); null se não for um valor. */
export function paraReais(t: string): string | null {
  const limpo = t.replace(/r\$|\s/gi, '')
  if (!/^\d{1,3}(\.\d{3})*(,\d{1,2})?$|^\d+(,\d{1,2})?$/.test(limpo)) return null
  const n = Number(limpo.replace(/\./g, '').replace(',', '.'))
  if (!(n > 0) || n > 1e7) return null
  return `R$ ${n.toLocaleString('pt-BR', { minimumFractionDigits: n % 1 ? 2 : 0, maximumFractionDigits: 2 })}`
}
const chaveAj = (x: { video: string; tempo: number }) => `${x.video}@${x.tempo.toFixed(1)}`

function comAjustes(itens: ValorOuvido[], ajustes: AjusteDinheiro[] | undefined) {
  return itens.map((v) => {
    const a = (ajustes ?? []).find((x) => x.video === v.video && Math.abs(x.tempo - v.tempo) < 1)
    return { ...v, acao: (a?.acao ?? 'manter') as ValorOuvido['acao'], texto: a?.acao === 'corrigir' && a.texto ? a.texto : v.ouvido }
  })
}

/** Selo com os valores que vão aparecer em pop-up ("R$ 412"); clique abre a lista para corrigir ou tirar. */
export function SeloValores({ loteId, c, mudar }: { loteId: string; c: Corte; mudar: (fn: (c: Corte) => void) => void }) {
  const [itens, setItens] = useState<ValorOuvido[] | null>(null)
  const [aberto, setAberto] = useState(false)
  const chaveTrechos = c.trechos.map((t) => `${t.video}:${t.inicio}-${t.fim}`).join('|')
  useEffect(() => {
    let vivo = true
    apiDia.valores(loteId, c.id).then((r) => vivo && setItens(r.itens)).catch(() => vivo && setItens([]))
    return () => { vivo = false }
  }, [loteId, c.id, chaveTrechos])
  const lista = useMemo(() => comAjustes(itens ?? [], c.dinheiro_ajustes), [itens, c.dinheiro_ajustes])
  if (!lista.length) return null
  const ficam = lista.filter((v) => v.acao !== 'tirar')
  const conferido = !!c.dinheiro_conferido || lista.some((v) => v.acao !== 'manter')
  return (
    <>
      <button type="button" onClick={(e) => { e.stopPropagation(); setAberto(true) }}
        title={`Valores em R$ que aparecem num pop-up na hora da fala. Clique para ${conferido ? 'ver, corrigir ou tirar' : 'conferir, corrigir ou tirar'}.`}
        className={cx('inline-flex h-[22px] max-w-[240px] items-center gap-1 truncate rounded-md border px-1.5 text-[12px] font-medium transition-colors',
          conferido ? 'border-sucesso/25 bg-sucesso/10 text-sucesso hover:bg-sucesso/15' : 'border-linha2 bg-painel3 text-texto2 hover:border-texto3 hover:text-texto')}>
        <CircleDollarSign className="h-3 w-3 shrink-0" strokeWidth={2.4} />
        <span className="num truncate">{ficam.length ? `Pop-up: ${ficam.map((v) => v.texto).join(' · ')}` : 'Sem pop-up de R$'}</span>
        {!conferido && <span className="shrink-0 text-texto3">· conferir</span>}
      </button>
      <ModalValores aberto={aberto} lista={lista} mudar={mudar}
        fechar={() => { setAberto(false); if (!c.dinheiro_conferido) mudar((x) => { x.dinheiro_conferido = true }) }} />
    </>
  )
}

function ModalValores({ aberto, fechar, lista, mudar }:
  { aberto: boolean; fechar: () => void; lista: ReturnType<typeof comAjustes>; mudar: (fn: (c: Corte) => void) => void }) {
  const [editando, setEditando] = useState<string | null>(null)
  const [texto, setTexto] = useState('')
  const aplicar = (v: ValorOuvido, acao: AjusteDinheiro['acao'] | 'manter', novo?: string) => mudar((x) => {
    const resto = (x.dinheiro_ajustes ?? []).filter((a) => !(a.video === v.video && Math.abs(a.tempo - v.tempo) < 1))
    x.dinheiro_ajustes = acao === 'manter' ? resto : [...resto, { video: v.video, tempo: v.tempo, acao, ouvido: v.ouvido, ...(novo ? { texto: novo } : {}) }]
  })
  const valido = (t: string) => paraReais(t) != null
  return (
    <Modal aberto={aberto} fechar={fechar} titulo="Conferir os valores" largura="max-w-lg">
      <p className="-mt-1 text-[13px] leading-5 text-texto2">O app ouviu estes valores e vai mostrar cada um num pop-up na hora da fala. Corrija se ouviu errado, ou tire o que não deve aparecer.</p>
      <ul className="mt-3 divide-y divide-linha rounded-xl border border-linha" onClick={(e) => e.stopPropagation()}>
        {lista.map((v) => {
          const k = chaveAj(v)
          const tirado = v.acao === 'tirar'
          return (
            <li key={k} className="px-3.5 py-2.5">
              <div className="flex items-center gap-3">
                <span className="num w-12 shrink-0 text-[12px] text-texto3" title="Quando aparece no corte (antes de tirar as pausas)">{mmss(v.t_no_corte)}</span>
                {editando === k ? (
                  <input className="campo num h-9 min-w-0 flex-1" autoFocus onFocus={(e) => e.currentTarget.select()} inputMode="decimal" value={texto} onChange={(e) => setTexto(e.target.value)} aria-label="Valor certo"
                    placeholder="Ex.: 1.008,50" onKeyDown={(e) => {
                      if (e.key === 'Enter' && valido(texto)) { aplicar(v, 'corrigir', paraReais(texto)!); setEditando(null) }
                      if (e.key === 'Escape') { e.stopPropagation(); setEditando(null) }
                    }} />
                ) : (
                  <span className={cx('num min-w-0 flex-1 text-[15px] font-semibold', tirado ? 'text-texto3 line-through' : 'text-texto')}>
                    {v.texto}{v.acao === 'corrigir' && <span className="ml-2 text-[12px] font-normal text-texto3 no-underline">(ouvido: {v.ouvido})</span>}
                  </span>
                )}
                <span className="flex shrink-0 items-center gap-1">
                  {editando === k ? (
                    <>
                      <Botao tam="sm" variante="fantasma" onClick={() => setEditando(null)}>Cancelar</Botao>
                      <Botao tam="sm" variante="primario" disabled={!valido(texto)} onClick={() => { aplicar(v, 'corrigir', paraReais(texto)!); setEditando(null) }}>Salvar</Botao>
                    </>
                  ) : v.acao !== 'manter' ? (
                    <Botao tam="sm" variante="fantasma" icone={Undo2} onClick={() => aplicar(v, 'manter')}>Desfazer</Botao>
                  ) : (
                    <>
                      <Botao tam="sm" variante="fantasma" icone={Pencil} onClick={() => { setEditando(k); setTexto(v.ouvido.replace(/^R\$\s*/, '')) }}>Corrigir</Botao>
                      <Botao tam="sm" variante="fantasma" icone={X} onClick={() => aplicar(v, 'tirar')}>Tirar</Botao>
                    </>
                  )}
                </span>
              </div>
              {v.frase && <p className="mt-1 pl-[60px] text-[12px] leading-4 text-texto3">“{v.frase}”</p>}
            </li>
          )
        })}
      </ul>
      <p className="mt-2.5 text-[12px] leading-4 text-texto3">Vale no vídeo final ao gerar (e na prévia, ao atualizar). A legenda continua com o que foi dito.</p>
      <div className="mt-5 flex justify-end"><Botao variante="primario" onClick={fechar}>Pronto</Botao></div>
    </Modal>
  )
}

// ------------------------------------------------------------------ P6: pergunta do resultado
export function SeloPergunta({ c, motorista = false }: { c: Corte; motorista?: boolean }) {
  if (!c.pergunta_resultado) return null
  return <Selo cor="violeta" icone={HelpCircle} titulo={`Este corte faz a pergunta do resultado (${motorista ? '“chuta quanto eu fiz”' : '“quanto você acha que custou?”'}): vai ao ar antes da revelação, e o comentário fixado sugerido puxa os chutes.`}>Pergunta do resultado</Selo>
}

/** Em "Mais ajustes": marcar/desmarcar a pergunta do resultado. 1.7.4: o exemplo do faturamento só no canal de motorista. */
export function AjustesExtras({ c, mudar, motorista = false }: { c: Corte; mudar: (fn: (c: Corte) => void) => void; motorista?: boolean }) {
  return (
    <div className="mt-3 rounded-xl border border-linha bg-painel2/30 px-3.5 py-1" onClick={(e) => e.stopPropagation()}>
      <Interruptor compacto ligado={!!c.pergunta_resultado} mudar={(v) => mudar((x) => { x.pergunta_resultado = v })}
        rotulo="É a pergunta do resultado"
        descricao={motorista ? '“Chuta aí quanto eu fiz?” Vai ao ar antes do corte que revela o valor, e o comentário para fixar puxa os chutes.'
          : '“Quanto você acha que custou?” Vai ao ar antes do corte que mostra a resposta, e o comentário para fixar puxa os chutes.'} />
    </div>
  )
}

// ------------------------------------------------------------------ P9: prévia do meme
export function PreviaMeme({ c }: { c: Corte }) {
  const toast = useToast()
  const [meme, setMeme] = useState<Meme | null>(null)
  const [buscando, setBuscando] = useState(false)
  const info = c.efeitos_usados?.meme
  if (!info) return null
  async function abrir() {
    setBuscando(true)
    try {
      const bib = await api.memes()
      const achado = bib.memes.find((m) => m.id === info![1] || m.nome === info![1] || m.titulo === info![1])
      if (!achado?.arquivo_url) toast.erro('Esse meme não está mais baixado neste PC.')
      else setMeme(achado)
    } catch (e) { toast.erro(e) } finally { setBuscando(false) }
  }
  return (
    <>
      <Botao tam="sm" variante="fantasma" icone={Play} carregando={buscando} onClick={abrir} className="-ml-1 mb-1.5">Ver o meme sozinho</Botao>
      <Modal aberto={!!meme} fechar={() => setMeme(null)} titulo={meme?.nome || 'Meme'} largura="max-w-sm">
        {meme?.arquivo_url && (
          meme.tipo === 'imagem' ? <img src={meme.arquivo_url} alt={meme.nome} className="mx-auto max-h-[50vh] rounded-xl" />
            : meme.tipo === 'som' ? <audio src={meme.arquivo_url} controls autoPlay className="w-full" />
            : <video src={meme.arquivo_url} controls autoPlay playsInline className="mx-auto max-h-[50vh] rounded-xl bg-black" />
        )}
        <p className="mt-3 text-[13px] leading-5 text-texto2">Entra aos <span className="num font-medium text-texto">{mmss(info[0])}</span> do corte, numa pausa da fala. Se não combinar, desligue “Meme automático” ou troque o status dele em Memes.</p>
      </Modal>
    </>
  )
}

// ------------------------------------------------------------------ P7: vídeos por câmera e hora
export type GrupoCamera = 'gopro' | 'celular' | 'outro'
export function cameraDe(v: VideoLote): GrupoCamera {
  const n = v.nome.toUpperCase()
  if (/^G[HXOP]\d{6}\.MP4$|^GOPR\d{4}|^GOPRO_G[HX]\d{4}_COMPLETO/.test(n)) return 'gopro'
  if (/^(VID|PXL|IMG|MOV|VIDEO)[-_]?\d|^\d{8}_\d{6}/.test(n) || v.vertical) return 'celular'
  return 'outro'
}
const ROTULO: Record<GrupoCamera, string> = { gopro: 'GoPro', celular: 'Celular', outro: 'Outros' }

/** Hora no relógio de um ponto do vídeo (gravado_em + t), "14:32"; null sem a hora da gravação. */
export function horaNoRelogio(v: VideoLote, t: number): string | null {
  const m = v.gravado_em?.match(/T(\d{2}):(\d{2})(?::(\d{2}))?/)
  if (!m) return null
  const s = Number(m[1]) * 3600 + Number(m[2]) * 60 + Number(m[3] ?? 0) + Math.max(0, t)
  return `${String(Math.floor(s / 3600) % 24).padStart(2, '0')}:${String(Math.floor(s / 60) % 60).padStart(2, '0')}`
}

export function horaGravacao(v: VideoLote): string | null {
  const m = v.gravado_em?.match(/T(\d{2}):(\d{2})/)
  return m ? `${m[1]}h${m[2]}` : null
}

/** Lista compacta: GoPro / Celular, cada vídeo com a hora da gravação e as marcas HiLight. */
export function VideosPorCamera({ videos, atual, escolher }: { videos: VideoLote[]; atual?: string; escolher?: (id: string) => void }) {
  const grupos = useMemo(() => {
    const g = new Map<GrupoCamera, VideoLote[]>()
    for (const v of [...videos].sort((a, b) => (a.gravado_em ?? '').localeCompare(b.gravado_em ?? ''))) {
      const k = cameraDe(v)
      g.set(k, [...(g.get(k) ?? []), v])
    }
    return (['gopro', 'celular', 'outro'] as GrupoCamera[]).filter((k) => g.has(k)).map((k) => ({ k, itens: g.get(k)! }))
  }, [videos])
  if (videos.length < 2) return null
  return (
    <div className="space-y-2.5">
      {grupos.map(({ k, itens }) => (
        <div key={k}>
          <div className="mb-1 flex items-center gap-1.5 text-[12px] font-semibold text-texto2">
            {k === 'gopro' ? <Camera className="h-3.5 w-3.5" /> : <Smartphone className="h-3.5 w-3.5" />}{ROTULO[k]} <span className="num font-normal text-texto3">{itens.length}</span>
          </div>
          <ul className="flex flex-wrap gap-1.5">
            {itens.map((v) => {
              const n = videos.findIndex((x) => x.id === v.id) + 1
              const hora = horaGravacao(v)
              return (
                <li key={v.id}>
                  <button type="button" onClick={() => escolher?.(v.id)} title={`${v.nome} · ${mmss(v.duracao)}${hora ? ` · gravado às ${hora}` : ''}`}
                    className={cx('inline-flex h-8 items-center gap-1.5 rounded-lg border px-2 text-[12px] transition-colors',
                      atual === v.id ? 'border-primario-borda bg-primario-fundo text-texto' : 'border-linha bg-painel2 text-texto2 hover:border-linha2 hover:text-texto')}>
                    <span className="num font-semibold text-texto">V{n}</span>
                    {hora && <span className="num">{hora}</span>}
                    <span className="num text-texto3">{mmss(v.duracao)}</span>
                    {!!v.hilights?.length && <span className="inline-flex items-center gap-0.5 text-info" title={`${v.hilights.length} marca(s) HiLight: ${v.hilights.map((t) => mmss2(t)).join(', ')}`}>
                      <Sparkles className="h-3 w-3" />{v.hilights.length}</span>}
                  </button>
                </li>
              )
            })}
          </ul>
        </div>
      ))}
    </div>
  )
}

// ------------------------------------------------------------------ pedido para este vídeo
/** `regraLote`: a regra do lote do canal ("5 cortes com 2 longos"); cada canal tem a sua (1.7.4). */
export function PedidoDoLote({ loteId, pedido, aviso, comIA, aoRefazer, modo = 'cortes', regraLote = '' }:
  { loteId: string; pedido?: string; aviso?: string | null; comIA: boolean; aoRefazer: () => void; modo?: 'cortes' | 'edicao'; regraLote?: string }) {
  const edicao = modo === 'edicao'
  const toast = useToast()
  const [aberto, setAberto] = useState(false)
  const [texto, setTexto] = useState(pedido ?? '')
  const [indo, setIndo] = useState(false)
  useEffect(() => setTexto(pedido ?? ''), [pedido])
  if (!pedido && !comIA) return null
  async function refazer() {
    setIndo(true)
    try {
      await apiDia.refazerPedido(loteId, texto)
      toast.ok(edicao ? 'Refazendo a montagem com o pedido novo (a transcrição é aproveitada).' : 'Refazendo a escolha com o pedido novo (a transcrição é aproveitada).')
      setAberto(false)
      aoRefazer()
    } catch (e) { toast.erro(e) } finally { setIndo(false) }
  }
  return (
    <div className="space-y-2">
      {(pedido || comIA) && (
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 rounded-xl border border-linha bg-painel px-3.5 py-2.5 text-[13px]">
          <MessageSquareText className="h-4 w-4 shrink-0 text-texto2" aria-hidden />
          <span className="min-w-0 flex-1 text-texto2">{pedido ? <>Pedido para este vídeo: <span className="text-texto">“{pedido}”</span></> : 'Sem pedido especial para este lote.'}</span>
          <Botao tam="sm" icone={RotateCcw} disabled={!comIA} onClick={() => setAberto(true)}
            title={comIA ? (edicao ? 'Refaz só a montagem, aproveitando a transcrição' : 'Refaz só a escolha dos momentos, aproveitando a transcrição') : 'Disponível com o Claude ligado (Configurações › Inteligência)'}>Refazer com outro pedido</Botao>
        </div>
      )}
      {aviso && <Aviso tipo="alerta" titulo="O Claude avisou">{aviso}</Aviso>}
      <Modal aberto={aberto} fechar={() => setAberto(false)} titulo="Refazer com outro pedido" largura="max-w-lg">
        <label className="rotulo" htmlFor="pedido-novo">O que você quer neste vídeo?</label>
        <CampoPedido id="pedido-novo" valor={texto} mudar={setTexto} exemplo={edicao ? EXEMPLOS_PEDIDO_EDICAO : undefined} />
        <p className="mt-2 text-[12px] leading-4 text-texto3">{edicao
          ? 'O app refaz só a montagem do vídeo (a transcrição é aproveitada, uns minutos). As cenas que você mexeu nesta revisão são trocadas pelas novas. As regras fixas continuam: privacidade e nada de encher linguiça.'
          : 'O app refaz só a escolha dos momentos (a transcrição é aproveitada, uns minutos). As suas edições nesta revisão são trocadas pelas sugestões novas. As regras fixas continuam: privacidade' + (regraLote ? `, ${regraLote}` : '') + ' e nada de encher linguiça.'}</p>
        <div className="mt-5 flex justify-end gap-2">
          <Botao variante="fantasma" onClick={() => setAberto(false)}>Cancelar</Botao>
          <Botao variante="primario" icone={RotateCcw} carregando={indo} onClick={refazer}>{edicao ? 'Refazer a montagem' : 'Refazer a escolha'}</Botao>
        </div>
      </Modal>
    </div>
  )
}
