import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Check, CheckCircle2, CheckSquare, Clock, Copy, ExternalLink, Film, FolderOpen, HardDriveDownload, History, Play, Plus, Search, Send, X } from 'lucide-react'
import { caminhoNoLote } from '../components/AbrirPasta'
import { api } from '../api/client'
import type { CorteBiblioteca } from '../api/types'
import { linkPublicar } from '../lib/publicar'
import { useTrilha } from '../components/Layout'
import { Miniatura, Video } from '../components/Midia'
import { useToast } from '../components/Toast'
import { Botao, BotaoCopiar, ErroCarregar, Esqueleto, Modal, Pagina, Segmentado, Selecao, Selo, Vazio } from '../components/ui'
import { copiar, cx, diaDeEpoch, mmss, plural, relativo, rotuloDia, situacaoHorario, textoHorario } from '../lib/formato'
import { useApp } from '../lib/contexto'
import { usePalco } from '../lib/tema'
import { infoRede, redesDe } from '../components/Postagem'
import { useDados } from '../lib/hooks'
import { BotaoCelular } from '../components/EnviarCelular'
import { ModalExportar } from '../components/ExportarCortes'
import { ComentarioFixar, ResultadoDoPost } from '../components/PosPostagem'
import { SeloAprovadoPeloApp } from '../components/FilaNoite'

function Cartao({ c, tocar, selecionando, marcado, marcar }:
  { c: CorteBiblioteca; tocar: () => void; selecionando?: boolean; marcado?: boolean; marcar?: () => void }) {
  const toast = useToast()
  const { config } = useApp()
  const palco = usePalco()
  const horizontal = c.formato === 'horizontal'
  const acao = 'flex h-8 w-8 items-center justify-center rounded-lg bg-black/60 text-white backdrop-blur transition-[background-color,transform] duration-150 hover:bg-primario hover:text-primario-texto active:scale-[.97]'
  const redes = redesDe(c.postado_em, c.modo, config)
  const em = c.postado_em ?? Object.fromEntries(redes.map((r) => [r, c.postado]))
  const feitas = redes.filter((r) => em[r]).length
  const diaC = c.dia ?? diaDeEpoch(c.criado)
  const dia = rotuloDia(diaC)
  return (
    <div className="group">
      <div className="relative aspect-[9/16] overflow-hidden rounded-xl border border-linha bg-painel2">
        {horizontal && <div {...palco} className="absolute inset-0 bg-painel2"><Miniatura src={c.miniatura_url} className="h-full w-full scale-125 blur-xl opacity-60" /></div>}
        <Miniatura src={c.miniatura_url} vertical className={cx('absolute inset-0 h-full w-full', horizontal && '!object-contain')} />
        <div className="pointer-events-none absolute inset-x-0 top-0 flex justify-between p-2">
          {c.postado || (redes.length > 0 && feitas === redes.length) ? <Selo sobreVideo cor="verde" icone={CheckCircle2}>Postado</Selo>
            : feitas > 0 ? <Selo sobreVideo icone={Send} titulo={`Postado em ${redes.filter((r) => em[r]).map((r) => infoRede(r).curto).join(', ')}`}>Postado em {feitas} de {redes.length}</Selo>
            : c.descartado ? <Selo sobreVideo>Não vai ser postado</Selo>
            : c.horario ? (situacaoHorario(diaC, c.horario) === 'futuro'
              ? <Selo sobreVideo icone={Clock} className="max-w-[calc(100%-16px)] truncate" titulo={`Postar às ${c.horario}${dia ? `, ${dia}` : ''} (horário sugerido; nada é agendado automaticamente)`}>{c.horario}{dia ? ` · ${dia}` : ''}</Selo>
              : <Selo sobreVideo icone={History} className="max-w-[calc(100%-16px)] truncate" titulo={textoHorario(diaC, c.horario)}>{situacaoHorario(diaC, c.horario) === 'passou' ? `Passou das ${c.horario}` : `Era para ${dia}`}</Selo>)
            : <span />}
        </div>
        <span className="num pointer-events-none absolute bottom-2 right-2 rounded bg-black/75 px-1.5 text-[12px] font-medium leading-[18px] text-white transition-opacity group-hover:opacity-0">{mmss(c.duracao)}</span>
        {selecionando && (
          <button type="button" {...palco} onClick={marcar} aria-pressed={marcado} aria-label={`${marcado ? 'Desmarcar' : 'Marcar'} ${c.titulo}`}
            className={cx('absolute inset-0 z-10 flex items-start justify-end p-2 transition-colors', marcado ? 'bg-primario/20 shadow-[inset_0_0_0_3px_rgb(var(--primario-contorno))]' : 'bg-black/10 hover:bg-black/25')}>
            <span className={cx('flex h-7 w-7 items-center justify-center rounded-lg border-2', marcado ? 'border-primario bg-primario text-primario-texto' : 'border-white/90 bg-black/40')}>
              {marcado && <Check className="h-4 w-4" strokeWidth={3} />}
            </span>
          </button>
        )}
        {horizontal && <span className="pointer-events-none absolute bottom-2 left-2 rounded bg-black/75 px-1.5 text-[12px] leading-[18px] text-white">16:9</span>}
        {/* ações ao passar o mouse */}
        <div {...palco} className="absolute inset-0 bg-gradient-to-t from-black/85 via-black/20 to-transparent opacity-0 transition-opacity focus-within:opacity-100 group-hover:opacity-100">
          <button onClick={tocar} aria-label={`Assistir ${c.titulo}`} title="Assistir"
            className="absolute left-1/2 top-1/2 flex h-11 w-11 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-white/95 text-black transition-transform hover:scale-105 active:scale-[.97]"><Play className="ml-0.5 h-5 w-5" fill="currentColor" /></button>
          <div className="absolute inset-x-0 bottom-2 flex justify-center gap-1.5">
            <button className={acao} title="Copiar legenda" aria-label="Copiar legenda"
              onClick={async () => (await copiar(c.legenda_completa)) ? toast.ok('Legenda copiada.') : toast.erro('Não consegui copiar.')}><Copy className="h-4 w-4" /></button>
            {c.url ? <button className={acao} title="Mostrar no Explorador (o vídeo já vem selecionado)" aria-label="Mostrar no Explorador"
              onClick={async () => { try { await api.abrirPasta('arquivo', c.lote, caminhoNoLote(c.url)); toast.info('O Explorador abriu com o vídeo selecionado.') } catch (e) { toast.erro(e) } }}><FolderOpen className="h-4 w-4" /></button> : null}
            <BotaoCelular compacto lote={c.lote} item={c.item_id} titulo={c.titulo} className={acao} />
            <Link className={acao} title="Abrir o lote" aria-label="Abrir o lote" to={`/lotes/${encodeURIComponent(c.lote)}`}><ExternalLink className="h-4 w-4" /></Link>
          </div>
        </div>
      </div>
      <div className="mt-2 px-0.5">
        <div className="line-clamp-2 text-[13px] font-medium leading-[18px]" title={c.titulo}>{c.titulo}</div>
        <div className="mt-1 truncate text-[12px] text-texto3">{relativo(c.criado)}{c.lote_nome ? ` · ${c.lote_nome}` : ''}</div>
        {c.aprovado_pelo_app && <SeloAprovadoPeloApp curto className="mt-1.5 max-w-full" />}
        {c.versao && <Selo cor={c.versao === 'curta' ? 'verde' : 'cinza'} className="mt-1.5 max-w-full truncate">
          {c.versao === 'curta' ? 'Curta · Reels/TikTok/Shorts' : 'Longa · YouTube'}</Selo>}
        <Link to={linkPublicar(c)}
          className="mt-2 inline-flex h-8 items-center gap-1.5 rounded-[10px] border border-linha bg-painel2 px-2.5 text-[13px] font-medium text-texto transition-colors hover:border-linha2 hover:bg-painel3">
          <Send className="h-3.5 w-3.5" />Publicar
        </Link>
      </div>
    </div>
  )
}

/** Nenhum vídeo pronto. 1.7.4: sem nenhum lote, o botão é "Novo lote" (o de ver os lotes abria outra tela vazia). */
function SemVideos() {
  const nav = useNavigate()
  const { dados: lotes, erro } = useDados(api.lotes)
  return (
    <Vazio icone={Film} titulo="Nenhum vídeo pronto ainda" texto="Quando você gerar os vídeos de um lote, eles aparecem aqui para copiar a legenda e marcar como postado."
      acao={!lotes && !erro ? undefined
        : lotes?.length === 0 ? <Botao variante="primario" icone={Plus} onClick={() => nav('/estudio')}>Novo lote</Botao>
          : <button onClick={() => nav('/lotes')} className="text-[14px] text-primario-claro hover:underline">Ver lotes esperando revisão</button>} />
  )
}

export default function MeusCortes() {
  useTrilha([{ rotulo: 'Acervo' }, { rotulo: 'Meus cortes' }])
  const [texto, setTexto] = useState('')
  const [busca, setBusca] = useState('')
  const [filtro, setFiltro] = useState<'todos' | 'cortes' | 'edicao'>('todos')
  const [ordem, setOrdem] = useState<'recentes' | 'nota'>('recentes')
  const [tocando, setTocando] = useState<CorteBiblioteca | null>(null)
  // G3: seleção múltipla e exportar
  const [selecionando, setSelecionando] = useState(false)
  const [marcados, setMarcados] = useState<Set<string>>(new Set())
  const [exportando, setExportando] = useState(false)
  const chaveDe = (c: CorteBiblioteca) => `${c.lote}/${c.item_id}${c.versao === 'curta' ? '/curta' : ''}`
  const alternar = (c: CorteBiblioteca) => setMarcados((m) => { const n = new Set(m); if (n.has(chaveDe(c))) n.delete(chaveDe(c)); else n.add(chaveDe(c)); return n })
  const sairDaSelecao = () => { setSelecionando(false); setMarcados(new Set()) }
  useEffect(() => {
    const t = setTimeout(() => setBusca(texto.trim()), 300)
    return () => clearTimeout(t)
  }, [texto])
  const limparBusca = () => { setTexto(''); setBusca('') }
  const { atividade } = useApp()
  const { dados, carregando, erro, recarregar, setDados } = useDados(() => api.cortes({ busca, filtro, ordem }), [busca, filtro, ordem])
  const escolhidos = (dados ?? []).filter((c) => marcados.has(chaveDe(c)))
  const mudarItem = (c: CorteBiblioteca, d: Partial<CorteBiblioteca>) => {
    setDados((l) => l?.map((x) => (chaveDe(x) === chaveDe(c) ? { ...x, ...d } : x)))
    setTocando((t) => (t && chaveDe(t) === chaveDe(c) ? { ...t, ...d } : t))
  }
  const postados = dados?.filter((c) => c.postado).length ?? 0

  return (
    <Pagina larga titulo="Meus cortes"
      descricao={dados ? (busca ? `${dados.length} de ${atividade?.n_cortes ?? dados.length} para “${busca}”` : `${dados.length} ${dados.length === 1 ? 'vídeo' : 'vídeos'} · ${postados} já postados`) : 'Todos os vídeos prontos, de todos os lotes.'}>
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <div className="relative w-[320px]">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-texto3" />
          <input className="campo pl-9 pr-9" placeholder="Buscar por título ou hashtag" value={texto} onChange={(e) => setTexto(e.target.value)} aria-label="Buscar"
            onKeyDown={(e) => { if (e.key === 'Escape') limparBusca() }} />
          {texto && <button type="button" aria-label="Limpar busca" title="Limpar busca (Esc)" onClick={limparBusca}
            className="absolute right-2 top-1/2 flex h-6 w-6 -translate-y-1/2 items-center justify-center rounded-md text-texto3 hover:bg-painel3 hover:text-texto"><X className="h-4 w-4" /></button>}
        </div>
        <Segmentado valor={filtro} mudar={setFiltro} opcoes={[{ valor: 'todos', rotulo: 'Todos' }, { valor: 'cortes', rotulo: 'Cortes' }, { valor: 'edicao', rotulo: 'Edição' }]} />
        <Selecao value={ordem} onChange={(e) => setOrdem(e.target.value as 'recentes' | 'nota')} className="ml-auto w-[190px]" aria-label="Ordenar">
          <option value="recentes">Mais recentes</option>
          <option value="nota">Melhor qualidade</option>
        </Selecao>
        {!selecionando && !!dados?.length && <Botao icone={CheckSquare} onClick={() => setSelecionando(true)} title="Marcar vários vídeos para copiar para uma pasta ou pen drive">Selecionar para exportar</Botao>}
      </div>
      {selecionando && (
        <div className="sticky top-0 z-20 -mx-1 mb-4 flex flex-wrap items-center gap-3 rounded-xl border border-primario-borda bg-painel px-4 py-2.5 shadow-flutua">
          <span className="num text-[14px] font-medium">{plural(marcados.size, 'vídeo marcado', 'vídeos marcados')}</span>
          <button type="button" className="h-8 rounded-lg px-2 text-[13px] text-texto2 hover:bg-painel2 hover:text-texto"
            onClick={() => setMarcados(marcados.size === (dados?.length ?? 0) ? new Set() : new Set((dados ?? []).map(chaveDe)))}>
            {marcados.size === (dados?.length ?? 0) ? 'Desmarcar todos' : `Marcar todos (${dados?.length ?? 0})`}
          </button>
          <span className="flex-1" />
          <Botao variante="fantasma" onClick={sairDaSelecao}>Cancelar</Botao>
          <Botao variante="primario" icone={HardDriveDownload} disabled={!marcados.size} onClick={() => setExportando(true)}>Exportar{marcados.size ? ` (${marcados.size})` : ''}</Botao>
        </div>
      )}

      {carregando && !dados && (
        <div className="grid grid-cols-5 gap-4 xl:grid-cols-6">{Array.from({ length: 6 }, (_, i) => <Esqueleto key={i} className="aspect-[9/16] rounded-xl" />)}</div>
      )}
      {erro && !dados && !carregando && <ErroCarregar titulo="Não consegui carregar os cortes" erro={erro} tentar={recarregar} />}
      {dados && dados.length === 0 && (busca || filtro !== 'todos'
        ? <Vazio icone={Search} titulo="Nada encontrado" texto="Tente outra palavra ou mude o filtro."
            acao={busca ? <Botao onClick={limparBusca}>Limpar busca</Botao> : undefined} />
        : <SemVideos />)}
      {dados && dados.length > 0 && (
        <div className="grid grid-cols-4 gap-x-4 gap-y-6 xl:grid-cols-5 min-[1400px]:grid-cols-6 2xl:grid-cols-7">
          {dados.map((c) => <Cartao key={chaveDe(c)} c={c} tocar={() => setTocando(c)}
            selecionando={selecionando} marcado={marcados.has(chaveDe(c))} marcar={() => alternar(c)} />)}
        </div>
      )}

      <Modal aberto={!!tocando} fechar={() => setTocando(null)} titulo={tocando?.titulo} largura={tocando?.formato === 'horizontal' ? 'max-w-4xl' : 'max-w-[440px]'}>
        {tocando && (
          <div>
            <div className="overflow-hidden rounded-xl bg-black">
              <Video src={tocando.url} poster={tocando.miniatura_url} controls autoPlay
                className={tocando.formato === 'horizontal' ? 'aspect-video w-full' : 'mx-auto aspect-[9/16] h-[min(66vh,720px)] w-auto'} textoSem="Vídeo pronto" />
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              <BotaoCopiar texto={tocando.titulo} rotulo="Título" />
              <BotaoCopiar texto={tocando.legenda_completa} rotulo="Legenda completa" variante="suave" />
              <BotaoCelular lote={tocando.lote} item={tocando.item_id} titulo={tocando.titulo} />
              <Link to={`/lotes/${encodeURIComponent(tocando.lote)}`} className="ml-auto self-center text-[13px] text-primario-claro hover:underline">Abrir o lote</Link>
            </div>
            <div className="mt-3 space-y-2.5">
              <ComentarioFixar lote={tocando.lote} item={tocando.item_id} texto={tocando.comentario_fixar} editado={tocando.comentario_editado}
                aoMudar={(t, ed) => mudarItem(tocando, { comentario_fixar: t, comentario_editado: ed })} />
              {(tocando.postado || Object.values(tocando.postado_em ?? {}).some(Boolean)) && (
                <ResultadoDoPost lote={tocando.lote} item={tocando.item_id} resultado={tocando.resultado_post}
                  aoSalvar={(r) => mudarItem(tocando, { resultado_post: r })} />
              )}
            </div>
          </div>
        )}
      </Modal>
      <ModalExportar aberto={exportando} fechar={() => setExportando(false)}
        itens={escolhidos.map((c) => ({ lote: c.lote, item: c.item_id }))} />
    </Pagina>
  )
}
