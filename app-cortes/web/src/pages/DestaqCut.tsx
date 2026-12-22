// Destaq Cut: a lista de projetos e a tela de projeto novo (?novo=1). O editor é pages/destaq/Projeto.tsx.
import { porcento } from '../lib/destaq/porcento'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { AlertTriangle, ChevronDown, ChevronUp, Clock, Loader2, Play, Plus, RotateCcw, Search, Send, Trash2, X } from 'lucide-react'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { apiDestaq } from '../api/destaq'
import type { ProjetoApagado, ResumoProjeto } from '../api/tiposDestaq'
import { useTrilha } from '../components/Layout'
import { MenuMais } from '../components/MenuMais'
import { Miniatura } from '../components/Midia'
import { useToast } from '../components/Toast'
import { useToastDesfazer } from '../components/ToastDesfazer'
import { Barra, Botao, BotaoIcone, ErroCarregar, Esqueleto, Pagina, Selo, Vazio, useConfirmar } from '../components/ui'
import { cx, mmss, plural, relativo } from '../lib/formato'
import { useDados } from '../lib/hooks'
import { toque } from '../components/CampoPedido'
import { VerPronto } from './destaq/Gerar'
import { levarSoltos, NovoProjeto } from './destaq/NovoProjeto'
import './destaq/destaq.css'

const SOZINHOS = ['preparando', 'gerando', 'fila']
const semAcento = (t: string) => t.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')

export default function DestaqCut() {
  const [q, setQ] = useSearchParams()
  const novo = q.get('novo') === '1'
  useTrilha(novo ? [{ rotulo: 'Destaq Cut', para: '/destaq-cut' }, { rotulo: 'Projeto novo' }] : [{ rotulo: 'Criar' }, { rotulo: 'Destaq Cut' }])
  const ir = useCallback((v: boolean) => setQ((x) => { const n = new URLSearchParams(x); if (v) n.set('novo', '1'); else n.delete('novo'); return n }), [setQ])
  // data-dc-fora: no celular, a confirmação destas telas tem o tamanho da do editor (destaq.css)
  return <div data-dc-fora className="contents">{novo ? <NovoProjeto voltar={() => ir(false)} /> : <Lista comecar={() => ir(true)} />}</div>
}

function Lista({ comecar }: { comecar: () => void }) {
  const { dados, setDados, erro, carregando, recarregar } = useDados(apiDestaq.listar, [], (d) => (d?.projetos.some((p) => SOZINHOS.includes(p.estado)) ? 3000 : 0))
  const confirmar = useConfirmar()
  const toast = useToast()
  const { mostrar, elemento } = useToastDesfazer(10000)
  const [busca, setBusca] = useState('')
  const todos = dados?.projetos ?? []
  const comBusca = todos.length > 12
  const achados = useMemo(() => (comBusca && busca.trim() ? todos.filter((p) => semAcento(p.nome).includes(semAcento(busca.trim()))) : todos), [todos, busca, comBusca])

  // soltou arquivos na lista: começa um projeto com eles
  useEffect(() => {
    const deArquivo = (e: DragEvent) => !!e.dataTransfer?.types.includes('Files')
    const sobre = (e: DragEvent) => { if (deArquivo(e)) e.preventDefault() }
    const solta = (e: DragEvent) => { if (!deArquivo(e)) return; e.preventDefault(); levarSoltos([...(e.dataTransfer?.files ?? [])]); comecar() }
    window.addEventListener('dragover', sobre); window.addEventListener('drop', solta)
    return () => { window.removeEventListener('dragover', sobre); window.removeEventListener('drop', solta) }
  }, [comecar])

  async function apagar(p: ResumoProjeto) {
    if (!(await confirmar({ titulo: `Apagar "${p.nome}"?`, texto: 'Os vídeos originais não são apagados. O projeto fica 30 dias na lixeira antes de sumir de vez.', confirmar: 'Apagar projeto', perigo: true }))) return
    try {
      await apiDestaq.apagar(p.id)
      setDados((d) => (d ? { ...d, projetos: d.projetos.filter((x) => x.id !== p.id), apagados: (d.apagados ?? 0) + 1 } : d))
      mostrar(`"${p.nome}" foi para a lixeira.`, () => void apiDestaq.restaurar(p.id).then(() => recarregar()).catch(toast.erro))
    } catch (e) { toast.erro(e) }
  }
  // apagado de dentro do editor (chat): o Desfazer aparece aqui, uma vez só
  const local = useLocation(), nav = useNavigate()
  const apagado = (local.state as { apagado?: { id: string; nome: string } } | null)?.apagado
  useEffect(() => {
    if (!apagado) return
    mostrar(`"${apagado.nome}" foi para a lixeira.`, () => void apiDestaq.restaurar(apagado.id).then(() => recarregar()).catch(toast.erro))
    nav(`${local.pathname}${local.search}`, { replace: true, state: null })
  }, [apagado]) // eslint-disable-line react-hooks/exhaustive-deps

  const vazia = !!dados && !todos.length
  return (
    <div className="max-[699px]:[&>div]:px-4">
      <Pagina titulo="Destaq Cut" larga={!vazia} descricao={vazia ? undefined : 'Fale ou escreva o que quer, e o vídeo muda na hora.'}
        acoes={dados && !vazia && <Botao variante="primario" icone={Plus} className="max-[999px]:h-11" onClick={comecar}>Projeto novo</Botao>}>
        {erro && <ErroCarregar titulo="Não consegui mostrar os projetos" erro={erro} tentar={recarregar} compacto={!!dados} className={dados ? 'mb-4' : ''} />}
        {!dados && !erro && carregando && (
          <div role="status" aria-label="Abrindo os projetos" className={GRADE}>{[0, 1, 2].map((k) => <Esqueleto key={k} className="h-[104px] rounded-card min-[700px]:h-[250px]" />)}</div>
        )}
        {vazia && <Convite comecar={comecar} />}
        {comBusca && (
          <div className="mb-4 flex flex-wrap items-center gap-3">
            <div className="relative w-full max-w-[360px]">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-texto3" aria-hidden />
              <input className="campo pl-9 pr-10 max-[999px]:h-11" value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="Procurar pelo nome" aria-label="Procurar projeto pelo nome" />
              {busca && <BotaoIcone icone={X} rotulo="Limpar a busca" className="absolute right-1 top-1/2 -translate-y-1/2" onClick={() => setBusca('')} />}
            </div>
            <span className="num text-[13px] text-texto2" aria-live="polite">{plural(achados.length, 'projeto', 'projetos')}</span>
          </div>
        )}
        {comBusca && !achados.length && <Vazio icone={Search} titulo={`Nenhum projeto com "${busca.trim()}"`} texto="Confira o nome ou limpe a busca." acao={<Botao onClick={() => setBusca('')}>Limpar a busca</Botao>} />}
        {achados.length > 0 && <ul className={GRADE} aria-label="Projetos">{achados.map((p) => <Projeto key={p.id} p={p} apagar={() => void apagar(p)} />)}</ul>}
        {(dados?.apagados ?? 0) > 0 && <Apagados n={dados!.apagados!} voltou={recarregar} />}
      </Pagina>
      {elemento}
    </div>
  )
}
/** A lixeira, no fim da lista: o que ainda dá para trazer de volta e quantos dias faltam. */
function Apagados({ n, voltou }: { n: number; voltou: () => void }) {
  const toast = useToast()
  const [aberto, setAberto] = useState(false)
  const [indo, setIndo] = useState<string | null>(null)
  const { dados, erro, recarregar } = useDados(() => (aberto ? apiDestaq.apagados() : Promise.resolve(undefined)), [aberto, n])
  async function trazer(p: ProjetoApagado) {
    setIndo(p.id)
    try { await apiDestaq.restaurar(p.id); toast.ok(`"${p.nome}" voltou para a lista.`); voltou() } catch (e) { toast.erro(e); void recarregar() } finally { setIndo(null) }
  }
  const some = (d: number) => (d <= 0 ? 'some hoje' : d === 1 ? 'some amanhã' : `some em ${d} dias`)
  return (
    <section className="mt-8" aria-label="Projetos apagados">
      <Botao variante="fantasma" icone={Trash2} aria-expanded={aberto} className="max-[999px]:h-11" onClick={() => setAberto(!aberto)}>Apagados ({n}){aberto ? <ChevronUp className="h-4 w-4" aria-hidden /> : <ChevronDown className="h-4 w-4" aria-hidden />}</Botao>
      {aberto && (erro && !dados ? <ErroCarregar compacto className="mt-3" titulo="Não consegui mostrar os apagados" erro={erro} tentar={recarregar} />
        : !dados ? <Esqueleto className="mt-3 h-14" /> : (
          <ul aria-label="Apagados" className="cartao mt-3 max-w-[640px] divide-y divide-linha overflow-hidden">
            {dados.projetos.map((p) => (
              <li key={p.id} className="flex items-center gap-3 px-4 py-2.5">
                <span className="min-w-0 flex-1"><span className="block truncate text-[14px] font-medium text-texto" title={p.nome}>{p.nome}</span><span className="num block text-[12px] leading-4 text-texto2">{some(p.dias)}</span></span>
                <Botao tam="sm" icone={RotateCcw} className="max-[999px]:!h-11" aria-label={`Trazer de volta ${p.nome}`} carregando={indo === p.id} disabled={indo !== null} onClick={() => void trazer(p)}>Trazer de volta</Botao>
              </li>
            ))}
          </ul>
        ))}
    </section>
  )
}
const GRADE = 'grid grid-cols-1 gap-3 min-[700px]:grid-cols-[repeat(auto-fill,minmax(270px,1fr))] min-[700px]:gap-5'

function Projeto({ p, apagar }: { p: ResumoProjeto; apagar: () => void }) {
  const nav = useNavigate()
  const [vendo, setVendo] = useState(false)
  const url = `/destaq-cut/${encodeURIComponent(p.id)}`
  const t = Date.parse(p.quando) / 1000
  const pct = porcento(p.progresso)
  const selo = p.estado === 'gerando' ? <Selo cor="violeta" icone={Loader2} className="[&>svg]:animate-spin">Gerando{p.progresso != null && <span className="num">{pct}%</span>}</Selo>
    : p.estado === 'preparando' ? <Selo icone={Loader2} className="[&>svg]:animate-spin">Preparando</Selo>
    : p.estado === 'fila' ? <Selo icone={Clock}>Na fila</Selo>
    : p.estado === 'erro' ? <Selo cor="vermelho" icone={AlertTriangle}>Não gerou</Selo>
    : p.pronto ? <Selo cor="verde">Pronto</Selo> : null
  return (
    <li className="cartao group relative flex transition-colors hover:border-linha2 hover:bg-painel2/40 min-[700px]:flex-col">
      <div className="relative m-2 h-[88px] w-[104px] shrink-0 overflow-hidden rounded-[10px] border border-linha bg-fundo min-[700px]:m-0 min-[700px]:aspect-video min-[700px]:h-auto min-[700px]:w-full min-[700px]:rounded-b-none min-[700px]:rounded-t-[13px] min-[700px]:border-0 min-[700px]:border-b">
        {/* em pé ou deitado, a imagem aparece inteira; atrás, ela mesma borrada */}
        {p.miniatura && <img src={p.miniatura} alt="" aria-hidden className="absolute inset-0 h-full w-full scale-110 object-cover opacity-45 blur-xl" />}
        <Miniatura src={p.miniatura} className={cx('relative h-full w-full', p.miniatura && '!object-contain')} />
        {p.dur > 0 && <span className="num absolute bottom-1.5 right-1.5 rounded-md bg-black/75 px-1.5 text-[12px] font-medium leading-5 text-white min-[700px]:bottom-2 min-[700px]:right-2">{mmss(p.dur)}</span>}
        {p.pronto && (
          <button type="button" aria-label={`Assistir ${p.nome}`} title="Assistir o vídeo pronto" onClick={() => setVendo(true)}
            className="absolute left-1/2 top-1/2 z-10 flex h-11 w-11 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border border-white/40 bg-black/65 text-white transition-colors hover:bg-black/85">
            <Play className="ml-0.5 h-5 w-5 fill-current" aria-hidden />
          </button>
        )}
      </div>
      <div className="flex min-w-0 flex-1 flex-col py-2.5 pl-1 pr-2 min-[700px]:px-4 min-[700px]:py-3">
        <h2 className="truncate font-sans text-[15px] font-semibold tracking-normal text-texto" title={p.nome}>
          <Link to={url} className="outline-none after:absolute after:inset-0 after:rounded-card focus-visible:after:ring-2 focus-visible:after:ring-foco">{p.nome}</Link>
        </h2>
        <div className="mt-auto flex min-h-8 items-center gap-2 pt-1">
          {!isNaN(t) && !SOZINHOS.includes(p.estado) && <span className="min-w-0 truncate text-[13px] text-texto2">{relativo(t)}</span>}
          {selo}
          <span className="flex-1" />
          <MenuMais rotulo={`Mais opções de ${p.nome}`} className="shrink-0 max-[999px]:-my-2 [&>button>svg:last-child]:hidden [&>button]:w-8 [&>button]:justify-center [&>button]:gap-0 [&>button]:overflow-hidden [&>button]:border [&>button]:border-linha/70 [&>button]:px-0 [&>button]:text-[0px] max-[999px]:[&>button]:h-11 max-[999px]:[&>button]:w-11" itens={[
            ...(p.pronto ? [{ icone: Play, rotulo: 'Assistir', dica: toque() ? 'E baixar o vídeo' : 'E mandar para o celular', fazer: () => setVendo(true) }, { icone: Send, rotulo: 'Publicar', dica: toque() ? 'Melhor no PC' : undefined, fazer: () => nav(`/publicar?lote=${encodeURIComponent(p.id)}&item=E1`) }] : []),
            { icone: Trash2, rotulo: 'Apagar projeto', dica: 'Os vídeos originais ficam onde estão', fazer: apagar },
          ]} />
        </div>
      </div>
      {p.estado === 'gerando' && p.progresso != null && <Barra valor={p.progresso} className="absolute inset-x-3 -bottom-px !h-[3px]" />}
      {vendo && <VerPronto id={p.id} nome={p.nome} fechar={() => setVendo(false)} />}
    </li>
  )
}

/** Sem projeto nenhum: mostra em um exemplo o que é o Destaq Cut. */
function Convite({ comecar }: { comecar: () => void }) {
  return (
    <section className="cartao grid items-center gap-8 overflow-hidden p-6 min-[1000px]:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)] min-[1000px]:p-9">
      <div>
        <h2 className="text-balance text-[30px] font-extrabold leading-[1.1] tracking-[-0.035em] text-texto min-[1280px]:text-[38px]">Fale o que quer e o vídeo muda</h2>
        <p className="mt-3 max-w-[46ch] text-[15px] leading-6 text-texto2">Escolha os vídeos e vá pedindo a edição no chat, do seu jeito. O app não corta nada sozinho, e tudo dá para desfazer.</p>
        <Botao variante="primario" tam="lg" icone={Plus} className="mt-6" onClick={comecar}>Começar um projeto</Botao>
        {/* aberto no próprio celular, "aqui no PC" não é verdade */}
        <p className="mt-3 max-w-[46ch] text-[13px] leading-5 text-texto2 [@media(pointer:coarse)]:hidden">Edite aqui no PC. Do celular, por enquanto, você manda os vídeos.</p>
      </div>
      <div aria-hidden className="flex items-center justify-center gap-4 rounded-2xl border border-linha bg-fundo p-5 min-[700px]:gap-6">
        <div className="flex min-w-0 max-w-[230px] flex-1 flex-col gap-2.5 text-[13px] leading-[18px]">
          <span className="self-end rounded-2xl rounded-br-md bg-painel3 px-3 py-2 text-texto">quando eu falar trezentos, coloca R$ 300 em verde</span>
          <span className="self-start rounded-2xl rounded-bl-md border border-linha bg-painel px-3 py-2 text-texto2"><b className="font-medium text-texto">Feito.</b> Coloquei em 1:23.</span>
          <span className="self-end rounded-2xl rounded-br-md bg-painel3 px-3 py-2 text-texto">bota uma risada depois</span>
          <span className="self-start rounded-2xl rounded-bl-md border border-linha bg-painel px-3 py-2 text-texto2"><b className="font-medium text-texto">Feito.</b> Risada em 1:25.</span>
        </div>
        <div className="relative aspect-[9/16] h-[236px] shrink-0 overflow-hidden rounded-xl border border-linha2 max-[699px]:h-[190px]" style={{ background: 'linear-gradient(180deg,#31465a 0%,#c98a55 46%,#33302d 47%,#1b1a19 100%)' }}>
          <span className="absolute left-1/2 top-[47%] h-[53%] w-[84%] -translate-x-1/2" style={{ background: 'linear-gradient(180deg,#5a5550,#2b2927)', clipPath: 'polygon(46% 0,54% 0,100% 100%,0 100%)' }} />
          <span className="absolute left-1/2 top-[50%] h-[50%] w-[3px] -translate-x-1/2" style={{ background: 'repeating-linear-gradient(180deg,#f0d9a8 0 12px,transparent 12px 24px)' }} />
          <span className="absolute inset-x-0 top-[22%] text-center font-titulo text-[25px] font-extrabold leading-none text-[#3EE58A]" style={{ WebkitTextStroke: '5px #000', paintOrder: 'stroke fill' }}>R$ 300</span>
          <span className="absolute inset-x-0 bottom-[17%] text-center font-titulo text-[13px] font-extrabold uppercase text-white" style={{ WebkitTextStroke: '3px #000', paintOrder: 'stroke fill' }}>trezentos conto</span>
        </div>
      </div>
    </section>
  )
}
