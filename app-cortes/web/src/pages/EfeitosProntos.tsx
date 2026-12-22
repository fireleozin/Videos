import { useMemo, useRef, useState } from 'react'
import {
  AudioLines, Ban, Check, ChevronDown, CircleDashed, Clock, Copy, Download, ExternalLink, FileArchive, Film, FolderOpen, Image as ImageIcon,
  Loader2, Lock, Package, Play, RotateCcw, Search, ShieldCheck, Sparkles, Square, Trash2, Wand2,
} from 'lucide-react'
import { apiEfeitos, comoEntra, ROTULO_CATEGORIA, urlPreviaAnimacao } from '../api/efeitosProntos'
import type { Animacao, BibliotecaEfeitos, CategoriaEfeito, EfeitoPronto, RelatorioPack, StatusEfeito } from '../api/efeitosProntos'
import { ArteAnimacao } from '../components/ArteAnimacao'
import { useTrilha } from '../components/Layout'
import { useToast } from '../components/Toast'
import { Aviso, Barra, Botao, BotaoIcone, Cartao, ErroCarregar, Esqueleto, Ficha, Modal, Pagina, Segmentado, Selo, Vazio, useConfirmar } from '../components/ui'
import { bytes, copiar, cx } from '../lib/formato'
import { useDados } from '../lib/hooks'

type Aba = 'todos' | CategoriaEfeito | 'animacoes'
type FiltroStatus = 'todos' | StatusEfeito
const ICONE: Record<CategoriaEfeito, typeof Film> = { sons: AudioLines, overlays: Sparkles, transicoes: Film, elementos: ImageIcon }
const UM: Record<CategoriaEfeito, string> = { sons: 'Som', overlays: 'Overlay', transicoes: 'Transição', elementos: 'Elemento' }
const seg = (s: number | null | undefined) =>
  s == null ? '' : `${(Math.round(s * 10) / 10).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} s`
const semAcento = (t: string) => t.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '')

// ------------------------------------------------------------------ cartão de um efeito
function MidiaEfeito({ e, aoBaixar }: { e: EfeitoPronto; aoBaixar: () => void }) {
  const caixa = 'flex h-[124px] flex-col items-center justify-center gap-2 rounded-lg px-3 text-center text-[13px]'
  if (e.baixando) {
    return (
      <div className={cx(caixa, 'border border-linha bg-painel2/60 text-texto2')}>
        {e.baixando === 'baixando' ? <Loader2 className="h-5 w-5 animate-spin text-primario-claro" /> : <Clock className="h-5 w-5 text-texto3" />}
        {e.baixando === 'baixando' ? 'Baixando e conferindo…' : 'Na fila para baixar'}
      </div>
    )
  }
  if (e.erro) {
    return (
      <div className={cx(caixa, 'border border-erro/30 bg-erro/[0.06]')}>
        <span className="line-clamp-3 text-[12px] leading-[17px] text-erro">{e.erro}</span>
        {!e.proprio && e.status !== 'fora' && <Botao tam="sm" icone={RotateCcw} onClick={aoBaixar}>Tentar de novo</Botao>}
      </div>
    )
  }
  if (e.arquivo_url) {
    if (e.categoria === 'sons') {
      return (
        <div className={cx(caixa, 'border border-linha bg-painel2/60')}>
          <AudioLines className="h-6 w-6 text-primario-claro/80" />
          <audio src={e.arquivo_url} controls preload="none" className="h-9 w-full" />
        </div>
      )
    }
    if (/\.(png|jpe?g|webp)(\?|$)/i.test(e.arquivo_url) || e.duracao == null) {
      return <img src={e.arquivo_url} alt={e.nome} className="h-[124px] w-full rounded-lg bg-[repeating-conic-gradient(#2a2d36_0_25%,#1d2027_0_50%)] bg-[length:16px_16px] object-contain" />
    }
    return <video src={e.arquivo_url} controls muted preload="metadata" className="h-[124px] w-full rounded-lg bg-black object-contain" />
  }
  if (e.baixado) {
    return <div className={cx(caixa, 'border border-linha bg-painel2/60 text-texto2')}><Check className="h-5 w-5 text-sucesso" />Arquivo pronto neste PC</div>
  }
  return (
    <div className={cx(caixa, 'border border-dashed border-linha2 text-texto3')}>
      {e.status === 'fora' ? 'Fora da biblioteca' : <>Ainda não baixado{e.tamanho_bytes ? ` · ${bytes(e.tamanho_bytes)}` : ''}</>}
      {e.status !== 'fora' && <Botao tam="sm" icone={Download} onClick={aoBaixar}>Baixar</Botao>}
    </div>
  )
}

function LinhaSeguranca({ e }: { e: EfeitoPronto }) {
  const [aberto, setAberto] = useState(false)
  if (!e.seguranca) return null
  const s = e.seguranca
  return (
    <div className="mt-2 rounded-lg border border-sucesso/20 bg-sucesso/[0.05] px-2.5 py-1.5 text-[12px] leading-[17px] text-texto2">
      <button type="button" onClick={() => setAberto((a) => !a)} aria-expanded={aberto}
        className="flex w-full items-center gap-1.5 text-left font-medium text-sucesso">
        <ShieldCheck className="h-3.5 w-3.5 shrink-0" />Conferido: é mídia de verdade
        <ChevronDown className={cx('ml-auto h-3.5 w-3.5 transition-transform', aberto && 'rotate-180')} />
      </button>
      {aberto && (
        <ul className="mt-1 space-y-0.5 text-texto2">
          <li>Tipo real: <span className="font-medium text-texto">{(s.tipo_real ?? '?').toUpperCase()}</span>{s.tamanho ? ` · ${bytes(s.tamanho)}` : ''}</li>
          {s.host && <li>Baixado de {s.host} (site oficial)</li>}
          <li className="num truncate" title={s.sha256}>sha256 {s.sha256.slice(0, 16)}…{s.hash_da_lista ? ' (igual ao da lista)' : ''}</li>
          <li>{s.antivirus}</li>
        </ul>
      )}
    </div>
  )
}

function CartaoEfeito({ e, aoMudar, aoBaixar, aoApagar }:
  { e: EfeitoPronto; aoMudar: (s: StatusEfeito) => void; aoBaixar: () => void; aoApagar: () => void }) {
  const Icone = ICONE[e.categoria]
  const fora = e.status === 'fora'
  const toast = useToast()
  const info = [UM[e.categoria], seg(e.duracao), e.resolucao?.replace('x', '×')].filter(Boolean).join(' · ')
  return (
    <Cartao className="flex flex-col p-3.5">
      <div className="flex items-start gap-2.5">
        <span className={cx('mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg',
          e.status === 'aprovado' ? 'bg-sucesso/10 text-sucesso' : 'bg-painel3 text-texto2')}>
          <Icone className="h-4 w-4" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="truncate text-[14px] font-semibold" title={e.nome}>{e.nome}</div>
          <div className="num mt-0.5 truncate text-[12px] text-texto3">{info}</div>
        </div>
      </div>
      <div className="mt-2.5 flex min-h-[22px] flex-wrap gap-1">
        {e.status === 'aprovado' && <Selo cor="verde" icone={Check}>Aprovado</Selo>}
        {e.status === 'a_conferir' && <Selo cor="amarelo" icone={CircleDashed} titulo="Confira a licença na página do item e aprove">A conferir</Selo>}
        {fora && <Selo icone={Ban}>Fora</Selo>}
        {e.proprio && <Selo cor="violeta" icone={Package} titulo={e.pack ?? undefined}>Seu pack</Selo>}
        {e.etiquetas.slice(0, 2).map((t) => <Selo key={t}>{t}</Selo>)}
      </div>
      <div className={cx('mt-3 transition-opacity', fora && e.arquivo_url && 'opacity-50 hover:opacity-100')}><MidiaEfeito e={e} aoBaixar={aoBaixar} /></div>
      <div className="mt-2.5 text-[12px] leading-[17px]">
        <div className="text-texto2">
          <span className="text-texto3">Licença: </span>
          {e.licenca_url ? <a href={e.licenca_url} target="_blank" rel="noreferrer" className="font-medium text-texto hover:underline">{e.licenca}</a>
            : <span className="font-medium text-texto">{e.licenca}</span>}
          {!e.proprio && <span className="text-texto3"> · {e.atribuicao_obrigatoria ? 'crédito obrigatório' : 'crédito opcional'}</span>}
        </div>
        {e.credito && <div className="mt-0.5 line-clamp-2 text-texto3" title={e.credito}>Crédito: {e.credito}</div>}
        {e.categoria !== 'sons' && <div className="mt-0.5 text-texto3">{comoEntra(e)}</div>}
      </div>
      <LinhaSeguranca e={e} />
      <div className="mt-auto flex items-center gap-1.5 pt-3">
        {fora ? (
          <Botao tam="sm" icone={RotateCcw} className="flex-1" onClick={() => aoMudar('a_conferir')}>Trazer de volta</Botao>
        ) : (
          <>
            <Botao tam="sm" icone={Check} className={cx('min-w-0 flex-1', e.status === 'aprovado' && '!border-sucesso/35 !bg-sucesso/10 !text-sucesso')}
              aria-pressed={e.status === 'aprovado'} title={e.status === 'aprovado' ? 'Clique para voltar a "a conferir"' : 'Conferi a licença: pode entrar nos vídeos'}
              onClick={() => aoMudar(e.status === 'aprovado' ? 'a_conferir' : 'aprovado')}>
              {e.status === 'aprovado' ? 'Aprovado' : 'Aprovar'}
            </Botao>
            <BotaoIcone icone={Ban} rotulo="Fora: não usar este efeito" onClick={() => aoMudar('fora')} />
          </>
        )}
        {e.credito && <BotaoIcone icone={Copy} rotulo="Copiar o crédito (para a descrição do post)"
          onClick={async () => { if (await copiar(e.credito!)) toast.ok('Crédito copiado. Cole na descrição do post.'); else toast.erro('Não consegui copiar.') }} />}
        {e.url_pagina && <a href={e.url_pagina} target="_blank" rel="noreferrer" title="Abrir a página do item (licença)" aria-label="Abrir a página do item"
          className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-texto2 hover:bg-painel3 hover:text-texto"><ExternalLink className="h-4 w-4" /></a>}
        {(e.proprio || e.baixado) && <BotaoIcone icone={Trash2} rotulo={e.proprio ? 'Apagar este efeito' : 'Apagar o arquivo baixado'} className="hover:text-erro" onClick={aoApagar} />}
      </div>
    </Cartao>
  )
}

// ------------------------------------------------------------------ animações do app
export function PreviaAnimacao({ a, className }: { a: Animacao; className?: string }) {
  const [tocar, setTocar] = useState(false)
  const url = urlPreviaAnimacao(a.id)
  if (tocar && url) {
    return <video src={url} autoPlay loop muted playsInline className={cx('aspect-[9/16] w-full rounded-lg bg-black object-cover', className)} />
  }
  return (
    <button type="button" onClick={() => setTocar(true)} disabled={!url} title={url ? 'Ver a animação de verdade' : undefined}
      className={cx('group relative block w-full overflow-hidden rounded-lg', className)}>
      <ArteAnimacao id={a.id} className="aspect-[9/16] w-full" />
      {url && (
        <span className="absolute inset-0 flex items-center justify-center bg-black/0 transition-colors group-hover:bg-black/30">
          <span className="flex h-9 w-9 items-center justify-center rounded-full bg-white/90 text-black opacity-0 shadow-lg transition-opacity group-hover:opacity-100">
            <Play className="ml-0.5 h-4 w-4" fill="currentColor" />
          </span>
        </span>
      )}
    </button>
  )
}

function CartaoAnimacao({ a }: { a: Animacao }) {
  return (
    <Cartao className="flex gap-3.5 p-3.5">
      <div className="w-[92px] shrink-0"><PreviaAnimacao a={a} /></div>
      <div className="min-w-0 flex-1">
        <div className="text-[14px] font-semibold">{a.nome}</div>
        <p className="mt-0.5 text-[13px] leading-[19px] text-texto2">{a.descricao}</p>
        <p className="mt-1.5 text-[12px] leading-[17px] text-texto3"><span className="font-medium text-texto2">Automático: </span>{a.auto}</p>
        <div className="mt-2 flex flex-wrap gap-1">
          <Selo cor="verde" icone={Wand2} titulo="Desenhada pelo próprio app: sem licença de terceiros e sem download">Feita pelo app</Selo>
          {a.dur != null && <Selo>{seg(a.dur)}</Selo>}
        </div>
      </div>
    </Cartao>
  )
}

// ------------------------------------------------------------------ importar pack
function ResultadoPack({ rel, fechar }: { rel: RelatorioPack | null; fechar: () => void }) {
  if (!rel) return null
  return (
    <Modal aberto fechar={fechar} titulo={`Pack “${rel.pack}”`} largura="max-w-lg">
      <div className="space-y-3 text-[14px]">
        <Aviso tipo={rel.importados.length ? 'ok' : 'alerta'} titulo={rel.importados.length === 1 ? '1 arquivo entrou na biblioteca' : `${rel.importados.length} arquivos entraram na biblioteca`}>
          Cada um passou pela conferência: é mídia de verdade (áudio, vídeo ou imagem), sem nada grudado no fim e{' '}
          conferido pelo antivírus quando o Windows tem o Defender.{rel.repetidos ? ` ${rel.repetidos} já estavam na biblioteca.` : ''}
        </Aviso>
        {rel.recusados.length > 0 && (
          <div>
            <div className="rotulo">Recusados e apagados ({rel.recusados.length})</div>
            <ul className="max-h-48 space-y-1 overflow-y-auto rounded-lg border border-linha p-2 text-[13px]">
              {rel.recusados.map((r) => (
                <li key={r.arquivo} className="flex gap-2"><Ban className="mt-0.5 h-3.5 w-3.5 shrink-0 text-erro" />
                  <span className="min-w-0"><span className="font-medium">{r.arquivo}</span><span className="text-texto3"> — {r.motivo}</span></span></li>
              ))}
            </ul>
          </div>
        )}
        {rel.licenca_texto && (
          <div>
            <div className="rotulo">Licença que veio no pack</div>
            <pre className="max-h-40 overflow-y-auto whitespace-pre-wrap rounded-lg border border-linha bg-painel2/50 p-2.5 font-sans text-[12px] leading-[18px] text-texto2">{rel.licenca_texto}</pre>
          </div>
        )}
        <p className="text-[12px] text-texto3">Use só packs que você tem o direito de usar (comprados, grátis com licença comercial ou feitos por você). Os arquivos ficam só neste PC.</p>
      </div>
      <div className="mt-5 flex justify-end"><Botao variante="primario" onClick={fechar}>Entendi</Botao></div>
    </Modal>
  )
}

// ------------------------------------------------------------------ página
export default function EfeitosProntos() {
  useTrilha([{ rotulo: 'Extras' }, { rotulo: 'Efeitos prontos' }])
  const toast = useToast()
  const confirmar = useConfirmar()
  const { dados, carregando, erro, setDados, recarregar } = useDados(apiEfeitos.biblioteca, [],
    (d) => (d?.fila.ativa || d?.itens.some((i) => i.baixando) ? 1500 : 0))
  const { dados: animacoes } = useDados(apiEfeitos.animacoes)
  const [aba, setAba] = useState<Aba>('todos')
  const [status, setStatus] = useState<FiltroStatus>('todos')
  const [busca, setBusca] = useState('')
  const [pedindo, setPedindo] = useState(false)
  const [importando, setImportando] = useState<number | null>(null)
  const [relatorio, setRelatorio] = useState<RelatorioPack | null>(null)
  const inputZip = useRef<HTMLInputElement>(null)

  const lista = dados?.itens ?? []
  const n = useMemo(() => ({
    aprovado: lista.filter((i) => i.status === 'aprovado').length,
    a_conferir: lista.filter((i) => i.status === 'a_conferir').length,
    baixados: lista.filter((i) => i.baixado).length,
    porCat: Object.fromEntries((['sons', 'overlays', 'transicoes', 'elementos'] as CategoriaEfeito[]).map((c) => [c, lista.filter((i) => i.categoria === c).length])),
  }), [lista])
  const termo = semAcento(busca.trim())
  const visiveis = aba === 'animacoes' ? [] : lista.filter((i) =>
    (aba === 'todos' || i.categoria === aba) && (status === 'todos' || i.status === status)
    && (!termo || semAcento(`${i.nome} ${i.etiquetas.join(' ')} ${i.credito ?? ''}`).includes(termo)))
  const faltam = lista.filter((i) => !i.proprio && !i.baixado && i.status !== 'fora' && (aba === 'todos' || aba === 'animacoes' || i.categoria === aba))
  const pesoFaltam = faltam.reduce((s, i) => s + (i.tamanho_bytes ?? 0), 0)

  const trocar = (novo: EfeitoPronto) => setDados((d) => d && { ...d, itens: d.itens.map((x) => (x.id === novo.id ? novo : x)) })

  async function mudarStatus(e: EfeitoPronto, s: StatusEfeito) {
    trocar({ ...e, status: s })
    try { trocar(await apiEfeitos.editar(e.id, { status: s })) } catch (x) { trocar(e); toast.erro(x) }
  }

  async function baixar(o: { ids?: string[]; categoria?: CategoriaEfeito; todos?: boolean }) {
    setPedindo(true)
    try {
      const r = await apiEfeitos.baixar(o)
      if (!o.ids) toast.info(r.na_fila ? `${r.na_fila === 1 ? '1 efeito entrou' : `${r.na_fila} efeitos entraram`} na fila.` : 'Nada para baixar.')
      recarregar()
    } catch (x) { toast.erro(x) } finally { setPedindo(false) }
  }

  async function parar() {
    setPedindo(true)
    try { await apiEfeitos.parar(); toast.info('Parei a fila. O que está baixando agora termina.'); recarregar() } catch (x) { toast.erro(x) } finally { setPedindo(false) }
  }

  async function apagar(e: EfeitoPronto) {
    const ok = await confirmar(e.proprio
      ? { titulo: `Apagar “${e.nome}”?`, texto: 'O efeito e o arquivo saem deste PC. Os vídeos já feitos não mudam.', confirmar: 'Apagar', perigo: true }
      : { titulo: `Apagar o arquivo de “${e.nome}”?`, texto: 'O item continua na lista; dá para baixar de novo quando quiser.', confirmar: 'Apagar arquivo', perigo: true })
    if (!ok) return
    try {
      const r = await apiEfeitos.apagar(e.id)
      if (r.item) trocar(r.item)
      else setDados((d) => d && { ...d, itens: d.itens.filter((x) => x.id !== e.id) })
    } catch (x) { toast.erro(x) }
  }

  async function importarZip(f: File) {
    setImportando(0)
    try {
      const r = await apiEfeitos.importarZip(f, setImportando).promessa
      setDados(r)
      setRelatorio(r.relatorio)
    } catch (x) { toast.erro(x) } finally { setImportando(null) }
  }

  async function importarPasta() {
    try {
      const { caminho } = await apiEfeitos.escolherPastaPack()
      if (!caminho) return
      setImportando(1)
      const r = await apiEfeitos.importarPasta(caminho)
      setDados(r)
      setRelatorio(r.relatorio)
    } catch (x) { toast.erro(x) } finally { setImportando(null) }
  }

  const abas: { valor: Aba; rotulo: string }[] = [
    { valor: 'todos', rotulo: `Todos${lista.length ? ` ${lista.length}` : ''}` },
    ...(['sons', 'overlays', 'transicoes', 'elementos'] as CategoriaEfeito[]).map((c) => ({ valor: c as Aba, rotulo: `${ROTULO_CATEGORIA[c]} ${n.porCat[c] ?? ''}`.trim() })),
    { valor: 'animacoes', rotulo: `Animações do app ${animacoes?.length ?? 6}` },
  ]

  return (
    <Pagina larga titulo="Efeitos prontos"
      descricao={<>Sons, overlays, transições e elementos grátis com licença para canal monetizado (Mixkit e Freesound CC0), seus packs e as animações do próprio app. <span className="font-medium text-texto">Escolha onde cada um entra na revisão, no editor do corte (Editar › Efeitos).</span></>}
      acoes={(
        <>
          <input ref={inputZip} type="file" accept=".zip,application/zip" hidden onChange={(ev) => { const f = ev.target.files?.[0]; if (f) importarZip(f); ev.target.value = '' }} />
          <Botao variante="fantasma" icone={FolderOpen} disabled={!dados || importando != null} onClick={importarPasta} title="Uma pasta do PC com sons, vídeos e imagens do seu pack">Importar pasta</Botao>
          <Botao variante="primario" icone={FileArchive} carregando={importando != null} disabled={!dados} onClick={() => inputZip.current?.click()}>Importar pack (.zip)</Botao>
        </>
      )}>
      {erro && !dados && !carregando && <ErroCarregar compacto className="mb-5" titulo="Não consegui abrir os efeitos prontos" erro={erro} tentar={recarregar} />}
      {carregando && !dados && <div className="grid grid-cols-3 gap-3">{[0, 1, 2].map((i) => <Esqueleto key={i} className="h-[74px]" />)}</div>}
      {dados && (
        <>
          {importando != null && (
            <Cartao className="mb-5 p-4">
              <div className="mb-1.5 flex items-center gap-2 text-[14px] font-medium"><Loader2 className="h-4 w-4 animate-spin text-primario-claro" />
                {importando < 1 ? 'Enviando o pack…' : 'Conferindo cada arquivo do pack (tipo real, fim do arquivo, antivírus)…'}</div>
              <Barra valor={importando} indeterminada={importando >= 1} />
            </Cartao>
          )}

          <PainelFila bib={dados} faltam={faltam.length} peso={pesoFaltam} aba={aba} pedindo={pedindo}
            baixarTodos={() => baixar(aba === 'todos' || aba === 'animacoes' ? { todos: true } : { categoria: aba })} parar={parar} />

          <div className="mb-4 flex flex-wrap gap-1.5" role="tablist" aria-label="Categorias">
            {abas.map((a) => (
              <Ficha key={a.valor} ativo={aba === a.valor} onClick={() => setAba(a.valor)}>{a.rotulo}</Ficha>
            ))}
          </div>

          {aba === 'animacoes' ? (
            <>
              <p className="mb-3 max-w-3xl text-[13px] leading-5 text-texto2">Desenhadas pelo próprio app na hora do vídeo (nada para baixar e nenhuma licença de terceiros). Clique no desenho para ver a animação de verdade.</p>
              <div className="grid grid-cols-[repeat(auto-fill,minmax(330px,1fr))] gap-3">
                {(animacoes ?? []).map((a) => <CartaoAnimacao key={a.id} a={a} />)}
              </div>
            </>
          ) : (
            <>
              <div className="mb-4 flex flex-wrap items-center gap-3">
                <div className="relative w-[300px]">
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-texto3" />
                  <input className="campo pl-9" value={busca} onChange={(ev) => setBusca(ev.target.value)} placeholder="Buscar (ex.: whoosh, fogo, dinheiro)" aria-label="Buscar efeito" />
                </div>
                <Segmentado<FiltroStatus> valor={status} mudar={setStatus} opcoes={[
                  { valor: 'todos', rotulo: 'Todos' }, { valor: 'a_conferir', rotulo: `A conferir ${n.a_conferir}` },
                  { valor: 'aprovado', rotulo: `Aprovados ${n.aprovado}` }, { valor: 'fora', rotulo: 'Fora' },
                ]} />
                <span className="num ml-auto text-[13px] text-texto3">{n.baixados} de {lista.length} neste PC</span>
              </div>
              {visiveis.length === 0 ? (
                <Vazio icone={Search} titulo="Nenhum efeito com esses filtros" texto="Troque a categoria, a situação ou a busca."
                  acao={<Botao onClick={() => { setBusca(''); setStatus('todos'); setAba('todos') }}>Limpar filtros</Botao>} />
              ) : (
                <div className="grid grid-cols-[repeat(auto-fill,minmax(270px,1fr))] gap-3">
                  {visiveis.map((e) => (
                    <CartaoEfeito key={e.id} e={e} aoMudar={(s) => mudarStatus(e, s)} aoBaixar={() => baixar({ ids: [e.id] })} aoApagar={() => apagar(e)} />
                  ))}
                </div>
              )}
            </>
          )}

          <Seguranca bib={dados} />
        </>
      )}
      <ResultadoPack rel={relatorio} fechar={() => setRelatorio(null)} />
    </Pagina>
  )
}

function PainelFila({ bib, faltam, peso, aba, pedindo, baixarTodos, parar }:
  { bib: BibliotecaEfeitos; faltam: number; peso: number; aba: Aba; pedindo: boolean; baixarTodos: () => void; parar: () => void }) {
  const f = bib.fila
  if (f.ativa) {
    const atual = f.atual ? bib.itens.find((i) => i.id === f.atual) : null
    return (
      <Cartao className="mb-5 p-4">
        <div className="flex items-center gap-4">
          <Loader2 className="h-5 w-5 shrink-0 animate-spin text-primario-claro" />
          <div className="min-w-0 flex-1">
            <div className="flex items-baseline justify-between gap-3 text-[14px]">
              <span className="truncate font-medium">Baixando {Math.min(f.total, f.feitos + 1)} de {f.total}{atual ? ` · ${atual.nome}` : ''}</span>
              {f.erros > 0 && <span className="num shrink-0 text-[12px] text-erro">{f.erros} com erro</span>}
            </div>
            <Barra className="mt-2" valor={f.total ? f.feitos / f.total : 0} />
            <p className="mt-1.5 text-[12px] text-texto3">Um por vez, só dos sites oficiais. Cada arquivo é conferido antes de entrar; o que não passar é apagado na hora.</p>
          </div>
          <Botao tam="sm" icone={Square} carregando={pedindo} onClick={parar}>Parar</Botao>
        </div>
      </Cartao>
    )
  }
  if (!faltam || aba === 'animacoes') return null
  const onde = aba === 'todos' ? '' : ` de ${ROTULO_CATEGORIA[aba as CategoriaEfeito].toLowerCase()}`
  return (
    <Cartao className="mb-5 flex items-center gap-4 p-4">
      <Download className="h-5 w-5 shrink-0 text-primario-claro" />
      <div className="min-w-0 flex-1 text-[14px]">
        <div className="font-medium">{faltam === 1 ? `1 efeito${onde} ainda não foi baixado` : `${faltam} efeitos${onde} ainda não foram baixados`}{peso ? ` (~${bytes(peso)})` : ''}</div>
        <div className="text-[12px] text-texto3">Baixe só o que for usar, ou todos de uma vez. Vídeos vêm na versão leve (720p), que já serve para overlay.</div>
      </div>
      <Botao icone={Download} carregando={pedindo} onClick={baixarTodos}>Baixar {aba === 'todos' ? 'todos' : ROTULO_CATEGORIA[aba as CategoriaEfeito].toLowerCase()}</Botao>
    </Cartao>
  )
}

function Seguranca({ bib }: { bib: BibliotecaEfeitos }) {
  const [aberto, setAberto] = useState(false)
  return (
    <div className="mt-8 space-y-3">
      {bib.packs.length > 0 && (
        <div className="rounded-xl border border-linha p-4">
          <div className="mb-2 flex items-center gap-2 text-[14px] font-medium"><Package className="h-4 w-4 text-texto2" />Seus packs</div>
          <ul className="divide-y divide-linha text-[13px]">
            {bib.packs.map((p) => (
              <li key={p.id} className="py-2">
                <div className="flex items-baseline gap-2"><span className="font-medium">{p.nome}</span>
                  <span className="num text-texto3">{p.n} {p.n === 1 ? 'arquivo' : 'arquivos'}{p.recusados ? ` · ${p.recusados} recusado${p.recusados === 1 ? '' : 's'}` : ''} · {new Date(p.importado_em * 1000).toLocaleDateString('pt-BR')}</span></div>
                {p.licenca_texto && <p className="mt-0.5 line-clamp-2 text-[12px] text-texto3" title={p.licenca_texto}>{p.licenca_texto}</p>}
              </li>
            ))}
          </ul>
        </div>
      )}
      <div className="rounded-xl border border-linha px-4 py-3">
        <button type="button" onClick={() => setAberto((a) => !a)} aria-expanded={aberto} className="flex w-full items-center gap-2 text-left text-[14px] font-medium">
          <ShieldCheck className="h-4 w-4 text-sucesso" />Como o app confere cada arquivo
          <ChevronDown className={cx('ml-auto h-4 w-4 text-texto3 transition-transform', aberto && 'rotate-180')} />
        </button>
        {aberto && (
          <ol className="mt-2 list-decimal space-y-1 pl-5 text-[13px] leading-5 text-texto2">
            <li>Só baixa de <b className="font-medium text-texto">{bib.hosts.join(', ')}</b>, por https, sem seguir para outro site.</li>
            <li>Só aceita áudio, vídeo e imagem; executável, script e arquivo compactado nunca entram (nem dentro de um pack).</li>
            <li>Confere o tipo de verdade pelos primeiros bytes (um programa renomeado para .mp4 é recusado) e abre no FFmpeg.</li>
            <li>Confere que nada está grudado depois do fim da mídia e que o tamanho bate com o da lista.</li>
            <li>Guarda o sha256: se o site trocar o arquivo, o app recusa e avisa.</li>
            <li>{bib.defender ? 'Passa cada arquivo novo no Windows Defender.' : 'No Windows, passa cada arquivo novo no Windows Defender.'}</li>
          </ol>
        )}
      </div>
      <p className="flex items-center gap-1.5 text-[12px] text-texto3">
        <Lock className="h-3.5 w-3.5" />Os arquivos ficam em {bib.pasta}. Nunca vão para a internet nem para a atualização do app. O app não baixa nem indica material pirata.
      </p>
    </div>
  )
}
