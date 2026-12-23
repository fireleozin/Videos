// Aba Biblioteca (1.8.0): o que está guardado no PC, quanto pesa e o que dá para apagar. Usar, aprovar e baixar continuam nas telas próprias.
import { useMemo, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { AudioLines, FolderOpen, HardDrive, Laugh, Library, Mic, Pin, Play, Search, Sparkles, Trash2, Video as IconeVideo } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { apiAcervo } from '../api/acervo'
import type { ItemAcervo, TipoAcervo } from '../api/acervo'
import { useTrilha } from '../components/Layout'
import { Miniatura, Video } from '../components/Midia'
import { BarraTocador, BotaoTocar, pararAudio, usePararAoSair } from '../components/Musica'
import { useToast } from '../components/Toast'
import { Aviso, Botao, BotaoIcone, Cartao, ErroCarregar, Esqueleto, Ficha, Modal, Pagina, Selecao, Selo, Vazio, useConfirmar } from '../components/ui'
import { useApp } from '../lib/contexto'
import { bytes, mmss, plural, relativo } from '../lib/formato'
import { useDados } from '../lib/hooks'

const TIPOS: { id: TipoAcervo; nome: string; icone: LucideIcon }[] = [
  { id: 'video', nome: 'Vídeos', icone: IconeVideo },
  { id: 'audio', nome: 'Músicas e áudios', icone: AudioLines },
  { id: 'meme', nome: 'Memes', icone: Laugh },
  { id: 'efeito', nome: 'Efeitos', icone: Sparkles },
  { id: 'voz', nome: 'Vozes e falas', icone: Mic },
]
const ICONE = Object.fromEntries(TIPOS.map((t) => [t.id, t.icone])) as Record<TipoAcervo, LucideIcon>
const ORDENS = { tamanho: 'Maiores primeiro', novos: 'Mais novos primeiro', antigos: 'Mais antigos primeiro', nome: 'Nome (A a Z)' }
type Ordem = keyof typeof ORDENS

const simples = (s: string) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
const soma = (l: ItemAcervo[]) => l.reduce((t, i) => t + i.tamanho, 0)

/** Uso e prazo são coisas diferentes e aparecem juntos: "usado" não quer dizer protegido (depois de gerado, o original sai na limpeza). */
function Situacao({ i }: { i: ItemAcervo }) {
  const u = i.usado_em
  return (
    <>
      {u.length === 1 ? <Link to={`/lotes/${encodeURIComponent(u[0].id)}`} title={`Abrir o lote “${u[0].nome}”`} className="rounded hover:underline"><Selo>Usado em 1 lote</Selo></Link>
        : u.length > 1 && <Selo titulo={u.map((x) => x.nome).join('\n')}>{`Usado em ${u.length} lotes`}</Selo>}
      {i.padrao && <Selo titulo="Escolhida em Configurações como a música dos vídeos">Música padrão</Selo>}
      {i.guardado && <Selo cor="verde" titulo="A limpeza automática nunca apaga este">Guardado</Selo>}
      {i.some_em_dias != null && <Selo cor="amarelo" titulo="A limpeza automática vai apagar. Para ficar com ele, clique em Guardar.">
        {i.some_em_dias < 1 ? 'Some em menos de 1 dia' : `Some em ${plural(i.some_em_dias, 'dia', 'dias')}`}</Selo>}
      {i.acao === 'tirar' && <Selo titulo="O app nunca apaga nada desta pasta">Na sua pasta</Selo>}
    </>
  )
}

function Linha({ i, ocupado, aoVer, aoMostrar, aoGuardar, aoApagar }:
  { i: ItemAcervo; ocupado: boolean; aoVer: () => void; aoMostrar: () => void; aoGuardar: () => void; aoApagar: () => void }) {
  const Icone = ICONE[i.tipo]
  return (
    <li className="flex items-center gap-3 px-4 py-3">
      {i.ver === 'audio' ? <BotaoTocar url={i.url} rotulo={i.nome} />
        : i.ver ? (
          <button type="button" onClick={aoVer} aria-label={`Ver ${i.nome}`} title="Ver"
            className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-linha2 bg-painel2 text-texto hover:border-texto3">
            <Play className="ml-0.5 h-4 w-4" fill="currentColor" />
          </button>
        ) : <span className="w-9 shrink-0" />}
      <span className="relative flex h-11 w-[72px] shrink-0 items-center justify-center overflow-hidden rounded-lg border border-linha bg-painel3">
        {i.miniatura_url ? <Miniatura src={i.miniatura_url} className="h-full w-full" /> : <Icone className="h-5 w-5 text-texto3" aria-hidden />}
      </span>
      <div className="min-w-0 flex-1">
        <div className="truncate text-[14px] font-medium text-texto" title={i.nome}>{i.nome}</div>
        <div className="num mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-[12px] text-texto3">
          <span>{i.origem}</span>
          {i.n && i.n > 1 ? <span>{i.n} arquivos</span> : i.duracao ? <span>{mmss(i.duracao)}</span> : null}
          {i.criado && <span>{relativo(i.criado)}</span>}
          <Situacao i={i} />
        </div>
      </div>
      <span className="num w-[72px] shrink-0 text-right text-[13px] font-medium text-texto">{bytes(i.tamanho)}</span>
      <span className="flex shrink-0 items-center">
        {i.guardado != null
          ? <BotaoIcone icone={Pin} ativo={i.guardado} className={i.guardado ? '[&_svg]:fill-current' : ''} aria-pressed={i.guardado} rotulo={i.guardado ? `Deixar de guardar ${i.nome}` : `Guardar ${i.nome} (a limpeza não apaga)`} aria-disabled={ocupado} onClick={() => !ocupado && aoGuardar()} />
          : <span className="w-8" />}
        <BotaoIcone icone={FolderOpen} rotulo={`Mostrar ${i.nome} na pasta`} onClick={aoMostrar} />
        <BotaoIcone icone={Trash2} rotulo={i.acao === 'tirar' ? `Tirar ${i.nome} da lista` : `Apagar ${i.nome} do PC`} data-lixeira aria-disabled={ocupado} onClick={() => !ocupado && aoApagar()} />
      </span>
    </li>
  )
}

function OQueOcupa({ vez }: { /** muda quando algo é apagado: soma de novo */ vez: number }) {
  const { dados, erro } = useDados(apiAcervo.ocupacao, [vez])
  if (erro) return null
  const maior = dados?.partes[0]?.tamanho || 1
  return (
    <Cartao className="p-4">
      <h2 className="flex items-center gap-2 text-[15px] font-semibold text-texto"><HardDrive className="h-4 w-4 text-texto3" aria-hidden />O que mais ocupa</h2>
      {!dados ? <div className="mt-3 space-y-2"><Esqueleto className="h-8" /><Esqueleto className="h-8" /><p className="text-[12px] text-texto3">Somando as pastas…</p></div> : (
        <>
          <p className="num mt-1 text-[13px] text-texto2">O app usa {bytes(dados.total)} ao todo.</p>
          <ul className="mt-3 space-y-3">
            {dados.partes.map((p) => (
              <li key={p.nome}>
                <div className="flex items-baseline justify-between gap-3 text-[13px] leading-5">
                  {p.para && p.para !== '/biblioteca' ? <Link to={p.para} className="text-primario-claro hover:underline">{p.nome}</Link> : <span className="text-texto2">{p.nome}</span>}
                  <span className="num shrink-0 text-texto">{bytes(p.tamanho)}</span>
                </div>
                <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-painel3" aria-hidden><div className="h-full rounded-full bg-primario shadow-fio" style={{ width: `${Math.max(2, (p.tamanho / maior) * 100)}%` }} /></div>
              </li>
            ))}
          </ul>
        </>
      )}
    </Cartao>
  )
}

export default function Biblioteca() {
  useTrilha([{ rotulo: 'Acervo' }, { rotulo: 'Biblioteca' }])
  usePararAoSair()
  const toast = useToast()
  const confirmar = useConfirmar()
  const { atualizarSistema } = useApp()
  const [q, setQ] = useSearchParams()
  const tipo = TIPOS.find((t) => t.id === q.get('tipo'))?.id ?? null
  const mudarTipo = (t: TipoAcervo | null) => setQ((p) => { const n = new URLSearchParams(p); if (t) n.set('tipo', t); else n.delete('tipo'); return n }, { replace: true })
  const { dados, erro, carregando, recarregar, setDados } = useDados(apiAcervo.listar)
  const [busca, setBusca] = useState('')
  const [ordem, setOrdem] = useState<Ordem>('tamanho')
  const [ocupado, setOcupado] = useState<string | null>(null)
  const [vez, setVez] = useState(0)
  const lista = useRef<HTMLUListElement>(null)
  const nav = useNavigate()
  const [vendo, setVendo] = useState<ItemAcervo | null>(null)
  const itens = useMemo(() => dados?.itens ?? [], [dados])
  const vista = useMemo(() => {
    const b = simples(busca.trim())
    const l = itens.filter((i) => (!tipo || i.tipo === tipo) && (!b || simples(`${i.nome} ${i.origem}`).includes(b)))
    return l.sort((x, y) => (ordem === 'tamanho' ? y.tamanho - x.tamanho : ordem === 'nome' ? x.nome.localeCompare(y.nome, 'pt-BR')
      : ordem === 'novos' ? (y.criado ?? 0) - (x.criado ?? 0) : (x.criado ?? 0) - (y.criado ?? 0)))
  }, [itens, tipo, busca, ordem])

  async function fazer(i: ItemAcervo, f: () => Promise<void>) {
    setOcupado(i.id)
    try { await f() } catch (e) { toast.erro(e) } finally { setOcupado(null); recarregar() }
  }
  async function apagar(i: ItemAcervo) {
    const preso = i.usado_em.find((u) => !u.livre)
    if (preso && i.acao === 'apagar') {
      if (await confirmar({ titulo: 'Um lote ainda precisa deste arquivo',
        texto: `“${preso.nome}” ainda usa este arquivo e não foi gerado. Gere ou apague o lote antes de apagar o arquivo.`, confirmar: 'Abrir o lote' })) nav(`/lotes/${encodeURIComponent(preso.id)}`)
      return
    }
    const tirar = i.acao === 'tirar'
    if (!(await confirmar({
      titulo: tirar ? `Tirar “${i.nome}” da lista?` : `Apagar “${i.nome}” do PC?`,
      texto: tirar ? 'O arquivo está numa pasta sua e continua lá. Só sai desta lista.' : (
        <>
          Libera {bytes(i.tamanho)}{i.n && i.n > 1 ? ` (${i.n} arquivos)` : ''}. Não dá para desfazer.
          {i.usado_em.length > 0 && <span className="mt-2 block text-atencao">Usado em {i.usado_em.map((u) => `“${u.nome}”`).join(', ')}, que já foi gerado. Os vídeos prontos ficam; {i.id.startsWith('download:') ? 'o lote não poderá ser gerado de novo' : 'se gerar de novo, sai sem ele'}.</span>}
          {i.id.startsWith('voz:') && <span className="mt-2 block text-atencao">Para ter esta voz de novo, será preciso gravar outra vez.{i.nuvem ? ' A cópia na ElevenLabs também é apagada, se a sua chave estiver no app.' : ''} As falas já geradas ficam.</span>}
          {i.padrao && <span className="mt-2 block text-atencao">É a música padrão dos seus vídeos: os próximos saem sem música até você escolher outra em Configurações.</span>}
          {i.tipo === 'meme' && <span className="mt-2 block">Os vídeos já feitos não mudam.</span>}
        </>
      ),
      confirmar: tirar ? 'Tirar da lista' : 'Apagar', perigo: !tirar,
    }))) return
    pararAudio()          // no Windows, arquivo tocando não pode ser apagado
    const pos = vista.findIndex((x) => x.id === i.id)
    await fazer(i, async () => {
      const r = await apiAcervo.apagar(i.id)
      setDados((d) => d && { ...d, itens: d.itens.filter((x) => x.id !== i.id) })
      setVez((n) => n + 1)
      // teclado: continua no item seguinte, em vez de voltar para o topo da página
      setTimeout(() => { const b = lista.current?.querySelectorAll<HTMLButtonElement>('[data-lixeira]'); b?.[Math.min(pos, b.length - 1)]?.focus() }, 60)
      toast.ok(tirar ? 'Saiu da lista. O arquivo continua na sua pasta.' : `${bytes(r.liberado)} liberados.`)
      if (r.aviso) toast.info(r.aviso)
      atualizarSistema()
    })
  }

  return (
    <Pagina titulo="Biblioteca" descricao="Tudo que você baixou ou criou e está neste PC, com o quanto ocupa. Ouça, veja, guarde ou apague.">
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-[minmax(0,1fr)_300px]">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Filtrar por tipo">
            <Ficha ativo={!tipo} onClick={() => mudarTipo(null)}>Tudo<span className="num text-texto3">{itens.length}</span></Ficha>
            {TIPOS.map((t) => {
              const l = itens.filter((i) => i.tipo === t.id)
              return <Ficha key={t.id} ativo={tipo === t.id} onClick={() => mudarTipo(t.id)} titulo={l.length ? bytes(soma(l)) : undefined}><t.icone className="h-3.5 w-3.5" aria-hidden />{t.nome}<span className="num text-texto3">{l.length}</span></Ficha>
            })}
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <div className="relative min-w-[220px] flex-1">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-texto3" aria-hidden />
              <input className="campo pl-9" value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="Buscar pelo nome ou pela origem" aria-label="Buscar na biblioteca" />
            </div>
            <Selecao value={ordem} onChange={(e) => setOrdem(e.target.value as Ordem)} className="w-[210px]" aria-label="Ordem">
              {Object.entries(ORDENS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </Selecao>
          </div>
          {dados && dados.falhas.length > 0 && <Aviso tipo="alerta" className="mt-3">Não consegui ler agora: {dados.falhas.join(', ')}. O resto está na lista.</Aviso>}
          {erro && !dados && <ErroCarregar erro={erro} tentar={recarregar} titulo="Não consegui abrir a biblioteca" className="mt-4" />}
          {carregando && !dados && <Esqueleto className="mt-4 h-64" />}
          {dados && (
            <>
              <p className="num mb-2 mt-4 text-[13px] text-texto2" role="status">{plural(vista.length, 'item', 'itens')} · {bytes(soma(vista))}</p>
              {vista.length === 0 ? (
                itens.length ? <Vazio icone={Search} titulo="Nada encontrado" texto="Tente outra palavra ou outro tipo." acao={<Botao onClick={() => { setBusca(''); mudarTipo(null) }}>Ver tudo</Botao>} />
                  : <Vazio icone={Library} titulo="Nada guardado ainda" texto="O que você baixar em Baixar mídia, Música, Memes e Efeitos, e as vozes que criar, aparece aqui." acao={<Link to="/baixar" className="text-[14px] text-primario-claro hover:underline">Ir para Baixar mídia</Link>} />
              ) : (
                <Cartao className="overflow-hidden p-0">
                  <ul ref={lista} className="divide-y divide-linha">
                    {vista.map((i) => <Linha key={i.id} i={i} ocupado={ocupado === i.id} aoVer={() => { pararAudio(); setVendo(i) }}
                      aoMostrar={() => { apiAcervo.mostrar(i.id).catch((e) => { toast.erro(e); recarregar() }) }}
                      aoGuardar={() => fazer(i, async () => {
                        await apiAcervo.guardar(i.id, !i.guardado)
                        setDados((d) => d && { ...d, itens: d.itens.map((x) => (x.id === i.id ? { ...x, guardado: !i.guardado, some_em_dias: null } : x)) })
                      })} aoApagar={() => apagar(i)} />)}
                  </ul>
                </Cartao>
              )}
            </>
          )}
        </div>
        <aside className="space-y-4">
          <OQueOcupa vez={vez} />
          <Cartao className="p-4">
            <h2 className="text-[15px] font-semibold text-texto">O que some sozinho</h2>
            <p className="mt-1 text-[13px] leading-5 text-texto2">
              {dados?.limpeza_dias == null ? 'A limpeza automática está desligada: nada some sozinho.'
                : <>O que você traz por Baixar mídia some {plural(dados.limpeza_dias, 'dia', 'dias')} depois, se nenhum lote usa, ou {plural(dados.limpeza_dias, 'dia', 'dias')} depois de o lote ser gerado. Clique em <b className="font-medium text-texto">Guardar</b> (<Pin className="inline h-3 w-3" aria-label="alfinete" />) para ficar com um. Músicas, memes, efeitos e vozes nunca somem.</>}
            </p>
            <p className="mt-2 text-[13px]"><Link to="/cortes" className="text-primario-claro hover:underline">Os vídeos prontos ficam em Meus cortes</Link></p>
          </Cartao>
        </aside>
      </div>
      <BarraTocador />
      <Modal aberto={!!vendo} fechar={() => setVendo(null)} titulo={vendo?.nome ?? ''} largura="max-w-3xl">
        {vendo?.ver === 'imagem' ? <img src={vendo.url ?? ''} alt={vendo.nome} className="mx-auto max-h-[70vh] rounded-lg" />
          : vendo && <Video src={vendo.url} controls autoPlay className="mx-auto max-h-[70vh] w-full rounded-lg bg-black" textoSem="Este vídeo não abre aqui" />}
        {vendo?.n && vendo.n > 1 ? <p className="mt-2 text-[13px] text-texto2">Mostrando o 1º de {vendo.n} arquivos.</p> : null}
      </Modal>
    </Pagina>
  )
}
