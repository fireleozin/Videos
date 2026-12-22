import { createContext, useContext, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { Link, NavLink, Outlet, useLocation, useMatch, useNavigate } from 'react-router-dom'
import {
  AlertTriangle, ChevronRight, Clapperboard, Download, Film, FolderOpen, Laugh, Layers, Loader2, Palette, PlugZap, Plus, Power, RotateCcw, Send, Settings,
  Sun, Target, Music2, Sparkles, Mic, Menu, Wand2,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { useApp } from '../lib/contexto'
import { useAtalho, useFora } from '../lib/hooks'
import { cx, faltam, gb, semIdsInternos } from '../lib/formato'
import { MOCK, api } from '../api/client'
import { useToast } from './Toast'
import { useLiberarEspaco } from './Limpeza'
import type { Trabalho } from '../api/types'
import { Barra, Botao, useConfirmar } from './ui'
import { Notificacoes } from './Notificacoes'
import { ChipAtualizacao } from './Atualizacao'
import { ModalNovidades } from './ModalNovidades'
import { BoasVindas } from './BoasVindas'
import { AjudaRodape } from './Diagnostico'
import { PerguntaRetomarFila } from './FilaNoite'
import { LogoDestaq, SLOGAN } from './LogoDestaq'

// ------------------------------------------------------------------ trilha (breadcrumb)
type Migalha = { rotulo: string; para?: string }
const TrilhaCtx = createContext<(m: Migalha[]) => void>(() => {})
export function useTrilha(m: Migalha[]) {
  const set = useContext(TrilhaCtx)
  const chave = JSON.stringify(m)
  useEffect(() => {
    set(m)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chave, set])
}

// ------------------------------------------------------------------ barra lateral
function Item({ para, icone: Icone, rotulo, contador, alerta, fim, titulo }:
  { para: string; icone: LucideIcon; rotulo: string; contador?: number; alerta?: boolean; fim?: boolean; titulo?: string }) {
  return (
    <NavLink
      to={para}
      end={fim}
      title={titulo}
      className={({ isActive }) => cx(
        'group flex h-9 items-center gap-2.5 rounded-[10px] px-2.5 text-[14px] transition-colors baixa:h-[30px] mini:h-7',
        isActive ? 'bg-painel3 text-texto shadow-[inset_0_0_0_1px_rgb(var(--linha2))]' : 'text-texto2 hover:bg-painel2 hover:text-texto',
      )}
    >
      {({ isActive }) => (
        <>
          <Icone className={cx('h-[17px] w-[17px] shrink-0', isActive ? 'text-primario-claro' : 'text-texto3 group-hover:text-texto2')} strokeWidth={1.9} />
          <span className="flex-1 truncate">{rotulo}</span>
          {!!contador && (
            <span className={cx('num min-w-[22px] rounded-full px-1.5 text-center text-[12px] font-semibold leading-5',
              alerta ? 'bg-primario text-primario-texto' : 'bg-painel3 text-texto2')}>{contador}</span>
          )}
        </>
      )}
    </NavLink>
  )
}

function Secao({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <div className="mt-4 baixa:mt-2 mini:mt-1.5 mini:border-t mini:border-linha mini:pt-1.5" role="group" aria-label={titulo}>
      {/* tela bem baixa (1366×768 com escala 125%): o título vira só uma linha, para o menu caber inteiro sem rolar */}
      <div className="mb-1 px-2.5 text-olho uppercase text-texto3 mini:hidden">{titulo}</div>
      <div className="space-y-0.5">{children}</div>
    </div>
  )
}

const rotuloDisco = (n: string) => (/^[a-z]:\\?$/i.test(n) ? `Disco ${n[0].toUpperCase()}` : 'Disco do app')
const letraDisco = (n: string) => (/^[a-z]:/i.test(n) ? `${n[0].toUpperCase()}:` : 'Disco')

/** Disco onde o app guarda tudo (Regra 0: o D:) e a situação dele: ok, pouco espaço (< 15 %) ou crítico (< 20 GB). */
export function useDiscoDoApp() {
  const { sistema } = useApp()
  const discoApp = (sistema?.disco_app ?? 'D:').toUpperCase()
  const principal = sistema?.armazenamento.find((d) => d.nome.toUpperCase() === discoApp) ?? sistema?.armazenamento[0]
  const outros = sistema?.armazenamento.filter((d) => d !== principal && /^[a-z]:/i.test(d.nome)) ?? []
  const situacao: 'ok' | 'pouco' | 'critico' = !principal ? 'ok'
    : principal.livre_gb < 20 ? 'critico' : principal.livre_gb / principal.total_gb < 0.15 ? 'pouco' : 'ok'
  return { sistema, principal, outros, situacao, rotuloDisco, letraDisco }
}

/** Uma linha só: "D: 120 GB livres" + "Liberar espaço". Os detalhes (vídeos do app, outros discos) ficam na dica e na tela Hoje. */
function Armazenamento() {
  const { sistema, principal, outros, situacao } = useDiscoDoApp()
  const { semConexao } = useApp()
  const { liberar, limpando } = useLiberarEspaco()
  const dica = sistema && principal
    ? [`${rotuloDisco(principal.nome)}: ${gb(principal.livre_gb)} livres de ${gb(principal.total_gb)}. O app guarda tudo neste disco.`,
      `Vídeos do app: ${gb(sistema.ocupado_gb_dados)}.`,
      ...outros.map((d) => `${rotuloDisco(d.nome)}: ${gb(d.livre_gb)} livres (o app não grava nada nele).`),
      'Tudo é processado no seu PC.'].join('\n')
    : undefined
  return (
    <div className="flex h-9 items-center gap-1 pl-2 baixa:h-8" title={dica}>
      {!sistema && (semConexao ? <span className="text-[12px] text-texto3">Disco: sem dados agora</span> : <div className="esqueleto h-3 flex-1" />)}
      {principal && (
        <>
          {situacao !== 'ok' && <AlertTriangle className={cx('h-3.5 w-3.5 shrink-0', situacao === 'critico' ? 'text-erro' : 'text-atencao')} aria-label="Pouco espaço" />}
          <span className={cx('num min-w-0 flex-1 truncate text-[12px]', situacao === 'critico' ? 'text-erro' : situacao === 'pouco' ? 'text-atencao' : 'text-texto2')}>
            <span className="font-semibold text-texto">{letraDisco(principal.nome)}</span> {gb(principal.livre_gb)} livres
          </span>
          <button type="button" disabled={limpando} onClick={liberar}
            title="Apaga originais e arquivos de trabalho que não fazem mais falta"
            className="h-8 shrink-0 rounded-lg px-2 text-[12px] font-medium text-texto2 transition-colors hover:bg-painel3 hover:text-texto disabled:opacity-60">
            {limpando ? 'Limpando…' : 'Liberar espaço'}
          </button>
        </>
      )}
    </div>
  )
}

function BotaoAbrirDados() {
  const toast = useToast()
  return (
    <button type="button" title="Abre a pasta do app no Explorador de Arquivos"
      className="inline-flex h-8 items-center gap-1.5 rounded-lg px-2 text-[12px] text-texto2 transition-colors hover:bg-painel2 hover:text-texto"
      onClick={async () => {
        try {
          await api.abrirPasta('dados')
          toast.info('Pasta aberta no Explorador de Arquivos.')
        } catch (e) {
          toast.erro(e)
        }
      }}>
      <FolderOpen className="h-3.5 w-3.5" /><span className="baixa:hidden">Abrir pasta</span><span className="hidden baixa:inline">Pasta</span>
    </button>
  )
}

function BarraLateral() {
  const { atividade, sistema } = useApp()
  const nav = useNavigate()
  // no Destaq Cut, começar é um projeto dele, não um lote do Estúdio. A tela já tem o botão forte: aqui ele é discreto
  const noDestaq = !!useMatch('/destaq-cut/*')
  const comecar = () => nav(noDestaq ? '/destaq-cut?novo=1' : '/estudio')
  useAtalho('n', comecar)
  return (
    <aside className="flex h-full w-[236px] shrink-0 flex-col border-r border-linha bg-painel/70 px-3 pb-3 pt-4 min-[1400px]:w-[248px] baixa:pt-3 curta:pb-2">
      {/* px-2.5: o "D" começa na mesma linha dos ícones do menu (o nav tem -mx-1 px-1, que se anulam) */}
      <Link to="/" className="block rounded-lg px-2.5 py-0.5" aria-label="Destaq: ir para Hoje" title="Destaq: ir para Hoje">
        <LogoDestaq className="block h-[26px] w-auto min-[1400px]:h-[28px]" titulo={false} />
        <span className="mt-1 block truncate text-[12px] text-texto3 curta:hidden">{SLOGAN}</span>
      </Link>

      <button
        onClick={comecar}
        className={cx('mt-5 flex h-11 shrink-0 items-center gap-2 rounded-xl px-3.5 text-[15px] font-semibold transition-[background-color,transform] duration-150 active:scale-[.97] baixa:mt-3 baixa:h-10 curta:mt-2.5 curta:h-9',
          noDestaq ? 'border border-linha2 bg-painel2 text-texto hover:bg-painel3' : 'bg-primario text-primario-texto shadow-[inset_0_1px_0_#ffffff33] hover:bg-primario-hover active:bg-primario-pressionado')}
      >
        <Plus className="h-[18px] w-[18px]" strokeWidth={2.4} />
        <span className="flex-1 text-left">{noDestaq ? 'Projeto novo' : 'Novo lote'}</span>
        <kbd className="rounded-md bg-white/15 px-1.5 text-[12px] font-medium leading-5">N</kbd>
      </button>

      <nav className="-mx-1 mt-3 flex-1 overflow-y-auto px-1 baixa:mt-2" aria-label="Navegação principal">
        <Item para="/" icone={Sun} rotulo="Hoje" fim />
        <Secao titulo="Criar">
          <Item para="/estudio" icone={Clapperboard} rotulo="Estúdio" />
          <Item para="/destaq-cut" icone={Wand2} rotulo="Destaq Cut" />
          <Item para="/baixar" icone={Download} rotulo="Baixar mídia" />
        </Secao>
        <Secao titulo="Acervo">
          <Item para="/lotes" icone={Layers} rotulo="Meus lotes" contador={atividade?.aguardando_revisao} alerta
            titulo={atividade?.aguardando_revisao ? `${atividade.aguardando_revisao} esperando sua revisão` : undefined} />
          <Item para="/cortes" icone={Film} rotulo="Meus cortes" contador={atividade?.n_cortes} />
          <Item para="/memes" icone={Laugh} rotulo="Memes" />
          <Item para="/musica" icone={Music2} rotulo="Música" />
          <Item para="/efeitos" icone={Sparkles} rotulo="Efeitos prontos" />
          <Item para="/voz" icone={Mic} rotulo="Clonar voz" />
        </Secao>
        <Secao titulo="Compartilhar">
          <Item para="/publicar" icone={Send} rotulo="Publicar" />
        </Secao>
        <Secao titulo="Ajustes">
          <Item para="/referencias" icone={Target} rotulo="Referências" />
          <Item para="/aparencia" icone={Palette} rotulo="Estilo dos vídeos" />
          <Item para="/configuracoes" icone={Settings} rotulo="Configurações" />
        </Secao>
      </nav>

      <div className="mt-2 shrink-0 border-t border-linha pt-2 baixa:mt-1.5 baixa:pt-1.5"><Armazenamento /></div>
      {/* tela baixa (1366×768 ou menos): Ajuda, Abrir pasta e Fechar numa linha só; a versão vai para o menu da Ajuda
          (e continua em Configurações › Sistema), para "Configurações" caber no menu sem rolar */}
      <div className="flex shrink-0 flex-col baixa:flex-row baixa:items-center baixa:justify-between baixa:gap-1">
        <AjudaRodape />
        <div className="flex shrink-0 items-center justify-between gap-1 text-[12px] text-texto3">
          <BotaoAbrirDados />
          {sistema && <span className="num truncate baixa:hidden" title="Versão instalada · tudo é processado no seu PC">v{sistema.versao}</span>}
          <BotaoFechar />
        </div>
      </div>
    </aside>
  )
}

/** Destaq Cut com um projeto aberto: o menu vira uma coluna de ícones de 56 px, para sobrar tela para a edição. */
const ICONES: { para: string; icone: LucideIcon; nome: string }[] = [
  { para: '/', icone: Sun, nome: 'Hoje' }, { para: '/estudio', icone: Clapperboard, nome: 'Estúdio' }, { para: '/destaq-cut', icone: Wand2, nome: 'Destaq Cut' },
  { para: '/lotes', icone: Layers, nome: 'Meus lotes' }, { para: '/memes', icone: Laugh, nome: 'Memes' }, { para: '/musica', icone: Music2, nome: 'Música' },
  { para: '/efeitos', icone: Sparkles, nome: 'Efeitos prontos' }, { para: '/publicar', icone: Send, nome: 'Publicar' }, { para: '/configuracoes', icone: Settings, nome: 'Configurações' },
]
function BarraIcones() {
  return (
    <aside className="hidden h-full w-14 shrink-0 flex-col items-center border-r border-linha bg-painel py-2 min-[1000px]:flex">
      <nav aria-label="Navegação principal" className="flex min-h-0 flex-1 flex-col gap-1 overflow-y-auto">
        {ICONES.map((x) => (
          <NavLink key={x.para} to={x.para} end={x.para === '/'} title={x.nome} aria-label={x.nome}
            className={({ isActive }) => cx('flex h-9 w-10 shrink-0 items-center justify-center rounded-[10px] transition-colors',
              isActive ? 'bg-painel3 text-texto shadow-[inset_0_0_0_1px_rgb(var(--linha2))]' : 'text-texto2 hover:bg-painel2 hover:text-texto')}>
            <x.icone className="h-[18px] w-[18px]" strokeWidth={1.9} />
          </NavLink>
        ))}
      </nav>
      <div className="flex shrink-0 flex-col items-center gap-1 [&_span]:hidden"><AjudaRodape /><BotaoFechar /></div>
    </aside>
  )
}

// ------------------------------------------------------------------ cabeçalho
const NOME_TRABALHO: Record<Trabalho['tipo'], string> = {
  analise: 'Analisando', renderizacao: 'Gerando vídeos', previa: 'Gerando prévia', download: 'Baixando', referencia: 'Estudando referência',
}

function rotuloTrabalho(t: Trabalho) {
  if (t.tipo === 'renderizacao' && t.total === 1) return 'Gerando o vídeo'
  if (t.tipo === 'renderizacao' && t.total) return `Gerando vídeo ${t.atual ?? 1} de ${t.total}`
  return NOME_TRABALHO[t.tipo]
}

/** `curto`: só o ícone e quantos são (no editor, a porcentagem que importa é a do próprio projeto). */
export function ChipAtividade({ curto = false }: { curto?: boolean }) {
  const { atividade } = useApp()
  const [aberto, setAberto] = useState(false)
  const ref = useFora<HTMLDivElement>(aberto, () => setAberto(false))
  const lista = atividade?.trabalhos ?? []
  if (!lista.length) return null
  const ordem: Trabalho['tipo'][] = ['renderizacao', 'analise', 'previa', 'download', 'referencia']
  const principal = [...lista].sort((a, b) => ordem.indexOf(a.tipo) - ordem.indexOf(b.tipo))[0]
  const pct = Math.round(principal.progresso * 100)
  return (
    <div ref={ref} className="relative">
      <button onClick={() => setAberto(!aberto)} aria-expanded={aberto}
        title={lista.length > 1 ? `${lista.length} trabalhos rodando. Clique para ver todos.` : 'Clique para ver detalhes'}
        aria-label={curto ? `O app está trabalhando em ${lista.length === 1 ? '1 coisa' : `${lista.length} coisas`}. Ver` : undefined}
        className={cx('flex h-8 items-center rounded-full border border-linha bg-painel2 text-[13px] hover:border-linha2', curto ? 'gap-1.5 px-2.5' : 'gap-2.5 pl-3 pr-3.5')}>
        <Loader2 className="h-3.5 w-3.5 animate-spin text-primario-claro" />
        {curto ? <span className="num text-texto2">{lista.length}</span> : <>
        <span className="font-medium text-texto">{rotuloTrabalho(principal)}</span>
        <Barra valor={principal.progresso} className="w-20 max-[1279px]:hidden" />
        <span className="num w-8 text-right text-texto2">{pct}%</span>
        {lista.length > 1 && <span className="num whitespace-nowrap rounded-full bg-painel3 px-2 text-[12px] leading-5 text-texto2">+{lista.length - 1}<span className="max-[1279px]:hidden"> {lista.length - 1 === 1 ? 'outro' : 'outros'}</span></span>}
        </>}
      </button>
      {aberto && (
        <div className="absolute right-0 top-10 z-40 w-[360px] animate-entra rounded-xl border border-linha2 bg-painel p-2 shadow-flutua">
          <div className="px-2 pb-1.5 pt-1 text-[12px] font-medium text-texto3">
            {lista.length === 1 ? '1 trabalho rodando' : `${lista.length} trabalhos rodando`} · clique para abrir
          </div>
          {lista.map((t, i) => {
            const corpo = (
              <div className="rounded-lg px-2 py-2 hover:bg-painel2">
                <div className="flex items-center justify-between gap-3 text-[13px]">
                  <span className="truncate font-medium text-texto">{rotuloTrabalho(t)} · <span className="font-normal text-texto2">{t.titulo}</span></span>
                  <span className="num text-texto2">{Math.round(t.progresso * 100)}%</span>
                </div>
                <Barra valor={t.progresso} className="mt-1.5 h-1" />
                {(t.mensagem || faltam(t.eta_s)) && (
                  <div className="mt-1 flex justify-between gap-3 text-[12px] text-texto3">
                    <span className="truncate">{semIdsInternos(t.mensagem)}</span>
                    {faltam(t.eta_s) && <span className="num shrink-0">{faltam(t.eta_s)}</span>}
                  </div>
                )}
              </div>
            )
            return t.lote
              ? <Link key={i} to={`/lotes/${encodeURIComponent(t.lote)}`} onClick={() => setAberto(false)} className="block">{corpo}</Link>
              : <div key={i}>{corpo}</div>
          })}
        </div>
      )}
    </div>
  )
}

function Cabecalho({ trilha, abrirMenu }: { trilha: Migalha[]; abrirMenu?: () => void }) {
  const { sistema } = useApp()
  return (
    <header className="relative z-30 flex h-12 shrink-0 items-center justify-between gap-4 border-b border-linha bg-fundo/80 px-6 backdrop-blur max-[999px]:gap-2 max-[999px]:px-3 xl:px-8">
      {abrirMenu && (
        <button type="button" onClick={abrirMenu} aria-label="Abrir o menu" className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-lg text-texto2 hover:bg-painel2 hover:text-texto min-[1000px]:hidden">
          <Menu className="h-5 w-5" />
        </button>
      )}
      <nav aria-label="Trilha" className="flex min-w-0 flex-1 items-center gap-1.5 overflow-hidden text-[13px]">
        {trilha.map((m, i) => (
          <span key={i} className={cx('flex items-center gap-1.5', i < trilha.length - 1 ? 'shrink-0' : 'min-w-0')}>
            {i > 0 && <ChevronRight className="h-3.5 w-3.5 shrink-0 text-texto3" />}
            {m.para && i < trilha.length - 1
              ? <Link to={m.para} className="-mx-1 inline-flex h-8 items-center truncate rounded-md px-1 text-texto2 hover:bg-painel2 hover:text-texto">{m.rotulo}</Link>
              : <span className={cx('truncate', i === trilha.length - 1 ? 'font-medium text-texto' : 'text-texto2')}>{m.rotulo}</span>}
          </span>
        ))}
      </nav>
      <div className="flex shrink-0 items-center gap-2.5">
        {MOCK && <span className="whitespace-nowrap rounded-full border border-atencao/30 bg-atencao/10 px-2.5 py-1 text-[12px] font-medium text-atencao" title="Dados de exemplo">Exemplo</span>}
        {sistema?.simulacao && <span className="rounded-full border border-atencao/30 bg-atencao/10 px-2.5 py-1 text-[12px] font-medium text-atencao" title="O app está em modo de simulação: nenhum vídeo é gerado de verdade.">Simulação</span>}
        <span className="contents max-[699px]:hidden"><ChipAtividade /><ChipAtualizacao /></span>
        <Notificacoes />
      </div>
    </header>
  )
}

/** Faixa única de "app fechado": as telas mostram só uma linha curta e voltam sozinhas quando o app abre. */
function FaixaAppFechado() {
  const { semConexao, tentarConectar } = useApp()
  const [tentando, setTentando] = useState(false)
  if (!semConexao) return null
  return (
    <div role="alert" className="flex shrink-0 items-center gap-3 border-b border-erro/30 bg-erro/[0.08] px-6 py-2 xl:px-8">
      <PlugZap className="h-4 w-4 shrink-0 text-erro" />
      <p className="min-w-0 flex-1 text-[13px] leading-5 text-texto2">
        <span className="font-semibold text-texto">O app está fechado.</span> Abra pelo atalho <span className="font-medium text-texto">Destaq</span> na área de trabalho; as telas voltam sozinhas.
      </p>
      <Botao tam="sm" icone={RotateCcw} carregando={tentando}
        onClick={() => { setTentando(true); tentarConectar(); setTimeout(() => setTentando(false), 800) }}>Tentar de novo</Botao>
    </div>
  )
}

/** "Fechar o app" de verdade (o servidor também), sem depender do ícone perto do relógio. */
function BotaoFechar() {
  const { atividade, semConexao } = useApp()
  const confirmar = useConfirmar()
  const [fechado, setFechado] = useState(false)
  if (MOCK || semConexao) return null
  if (fechado) return <span className="px-2 text-texto3">Fechado</span>
  return (
    <button type="button" className="inline-flex h-8 items-center gap-1.5 rounded-lg px-2 text-texto3 transition-colors hover:bg-painel2 hover:text-erro" title="Fechar o Destaq (não desliga o PC)" aria-label="Fechar o Destaq (não desliga o PC)"
      onClick={async () => {
        const ocupado = !!atividade?.trabalhos.length
        if (!(await confirmar({
          titulo: 'Fechar o Destaq?',
          texto: ocupado ? 'Ainda tem coisa sendo processada. Ela para agora e continua (ou recomeça) quando você abrir o app de novo.' : 'Para abrir de novo, use o atalho Destaq.',
          confirmar: 'Fechar o app', perigo: ocupado,
        }))) return
        try { await api.sair() } catch { /* já fechando */ }
        setFechado(true)
        setTimeout(() => { try { window.close() } catch { /* janela do navegador */ } }, 600)
      }}>
      <Power className="h-3.5 w-3.5 baixa:text-texto2" /><span className="baixa:hidden">Fechar</span>
    </button>
  )
}

// ------------------------------------------------------------------ sinal da janela
/** A cada 20 s avisa o app que a janela está aberta. Sem sinal (janela fechada) e sem nada processando, o app fecha. */
function useSinalDaJanela() {
  useEffect(() => {
    if (MOCK) return
    const mandar = () => { void api.sinal().catch(() => {}) }
    mandar()
    const t = setInterval(mandar, 20000)
    // janela fechando: avisa na hora (se for só um recarregar, o próximo sinal chega antes de o app fechar)
    const fechando = () => { try { navigator.sendBeacon('/api/sinal?fechando=true') } catch { /* sem suporte */ } }
    window.addEventListener('pagehide', fechando)
    return () => { clearInterval(t); window.removeEventListener('pagehide', fechando) }
  }, [])
}

export function Layout() {
  const [trilha, setTrilha] = useState<Migalha[]>([])
  useSinalDaJanela()
  // 1.7.2: trocou de tela: a página nova começa do topo (o <main> rola, não a janela). Com âncora (#secao), quem rola
  // é a própria tela, até a seção.
  const { pathname, search, hash } = useLocation()
  // Destaq Cut: funciona também em janela estreita e no celular (as outras telas pedem 1000 px)
  const noDestaq = !!useMatch('/destaq-cut/*')
  const noEditor = !!useMatch('/destaq-cut/:id')
  const [gaveta, setGaveta] = useState(false)
  useEffect(() => { setGaveta(false) }, [pathname, search])
  useEffect(() => {
    if (!gaveta) return
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && setGaveta(false)
    document.addEventListener('keydown', esc)
    return () => document.removeEventListener('keydown', esc)
  }, [gaveta])
  useEffect(() => {
    if (!hash) document.getElementById('conteudo')?.scrollTo({ top: 0 })
  }, [pathname]) // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <TrilhaCtx.Provider value={setTrilha}>
      <a href="#conteudo" onClick={(e) => { e.preventDefault(); document.getElementById('conteudo')?.focus() }}
        className="fixed left-3 top-3 z-[60] inline-flex h-10 -translate-y-[calc(100%+24px)] items-center rounded-lg bg-primario px-3 text-[14px] font-semibold text-primario-texto shadow-flutua transition-transform focus:translate-y-0">
        Pular para o conteúdo
      </a>
      <div className={cx('flex h-full overflow-clip', !noDestaq && 'min-w-[1000px]')}>
        {noEditor ? <BarraIcones /> : noDestaq ? (
          <>
            <div className="h-full shrink-0 max-[999px]:hidden"><BarraLateral /></div>
            {gaveta && (
              <div className="fixed inset-0 z-50 flex bg-black/60 min-[1000px]:hidden" onMouseDown={() => setGaveta(false)}>
                <div role="dialog" aria-modal="true" aria-label="Menu" className="h-full bg-painel shadow-flutua" onMouseDown={(e) => e.stopPropagation()}><BarraLateral /></div>
              </div>
            )}
          </>
        ) : <BarraLateral />}
        <div className="flex min-w-0 flex-1 flex-col">
          {!noEditor && <Cabecalho trilha={trilha} abrirMenu={noDestaq ? () => setGaveta(true) : undefined} />}
          <FaixaAppFechado />
          <main id="conteudo" tabIndex={-1} className={cx('relative min-h-0 flex-1 outline-none', noEditor ? 'overflow-hidden' : 'overflow-y-auto')}>
            <Outlet />
          </main>
          <ModalNovidades />
          <BoasVindas />
          <PerguntaRetomarFila />
        </div>
      </div>
    </TrilhaCtx.Provider>
  )
}
