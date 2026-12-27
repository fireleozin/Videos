import { apiRedes, NA_FILA } from '../api/redes'
import { createContext, useContext, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  AlertTriangle, ChevronRight, Clapperboard, Download, Film, FolderOpen, Laugh, Layers, Library, Loader2, Palette, PlugZap, Plus, Power, RotateCcw, Send, Settings,
  Moon, Sun, Target, Music2, Sparkles, Mic,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { useApp } from '../lib/contexto'
import { useAtalho, useFora } from '../lib/hooks'
import { cx, faltam, gb, semIdsInternos } from '../lib/formato'
import { aplicarFundo, segurarCores, useCores } from '../lib/tema'
import { liberarSaida, temMudancaSemSalvar } from '../lib/sairSemSalvar'
import { MOCK, api } from '../api/client'
import { useToast } from './Toast'
import { useLiberarEspaco } from './Limpeza'
import type { Trabalho } from '../api/types'
import { Barra, Botao, BotaoIcone, useConfirmar } from './ui'
import { Notificacoes } from './Notificacoes'
import { ChipAtualizacao } from './Atualizacao'
import { ModalNovidades } from './ModalNovidades'
import { BoasVindas } from './BoasVindas'
import { AjudaTopo } from './Diagnostico'
import { EntrarContas } from './EntrarContas'
import { ErrosGuardados } from './ErrosGuardados'
import { TelaAtualizando, avisarQueFechou } from './TelaAtualizando'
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

const EXTRAS: { para: string; icone: LucideIcon; rotulo: string }[] = [
  { para: '/memes', icone: Laugh, rotulo: 'Memes' },
  { para: '/musica', icone: Music2, rotulo: 'Música' },
  { para: '/efeitos', icone: Sparkles, rotulo: 'Efeitos prontos' },
  { para: '/voz', icone: Mic, rotulo: 'Clonar voz' },
  { para: '/referencias', icone: Target, rotulo: 'Referências' },
]

/** O que não é do dia a dia fica recolhido. Dentro de uma dessas telas, o grupo aparece aberto. */
function Extras() {
  const { pathname } = useLocation()
  const aqui = EXTRAS.some((x) => pathname.startsWith(x.para))
  const [aberto, setAberto] = useState(() => { try { return localStorage.getItem('menu-extras') === '1' } catch { return false } })
  const mostra = aberto || aqui
  const ref = useRef<HTMLDivElement>(null)
  // tela baixa: o grupo abre para baixo da dobra; rola o menu até o fim dele
  useEffect(() => { if (mostra) ref.current?.scrollIntoView({ block: 'end' }) }, [mostra])
  const trocar = () => {
    if (aqui) return
    setAberto(!mostra)
    try { localStorage.setItem('menu-extras', mostra ? '0' : '1') } catch { /* só lembrança */ }
  }
  return (
    <div ref={ref} className="mt-3 baixa:mt-2 mini:mt-1.5">
      <button type="button" onClick={trocar} disabled={aqui} aria-expanded={mostra} aria-controls={mostra ? 'menu-extras' : undefined} title="Memes, Música, Efeitos prontos, Clonar voz e Referências"
        className="flex h-9 w-full items-center gap-2.5 rounded-[10px] px-2.5 text-left text-[14px] text-texto2 hover:bg-painel2 hover:text-texto baixa:h-[30px] mini:h-7">
        <ChevronRight className={cx('h-[17px] w-[17px] shrink-0 text-texto3 transition-transform', mostra && 'rotate-90')} />Extras
      </button>
      {mostra && <div id="menu-extras" className="space-y-0.5">{EXTRAS.map((x) => <Item key={x.para} {...x} />)}</div>}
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
  useAtalho('n', () => nav('/estudio'))
  return (
    <aside className="flex h-full w-[236px] shrink-0 flex-col border-r border-linha bg-painel/70 px-3 pb-3 pt-4 min-[1400px]:w-[248px] baixa:pt-3 curta:pb-2">
      {/* px-2.5: o "D" começa na mesma linha dos ícones do menu (o nav tem -mx-1 px-1, que se anulam) */}
      <Link to="/" className="block rounded-lg px-2.5 py-0.5" aria-label="Destaq: ir para Hoje" title="Destaq: ir para Hoje">
        <LogoDestaq className="block h-[26px] w-auto min-[1400px]:h-[28px]" titulo={false} />
        <span className="mt-1 block truncate text-[12px] text-texto3 curta:hidden">{SLOGAN}</span>
      </Link>

      <button
        onClick={() => nav('/estudio')}
        className="mt-5 flex h-11 shrink-0 items-center gap-2 rounded-xl bg-primario px-3.5 text-[15px] font-semibold text-primario-texto shadow-botao-forte transition-[background-color,transform] duration-150 hover:bg-primario-hover active:scale-[.97] active:bg-primario-pressionado baixa:mt-3 baixa:h-10 curta:mt-2.5 curta:h-9"
      >
        <Plus className="h-[18px] w-[18px]" strokeWidth={2.4} />
        <span className="flex-1 text-left">Novo lote</span>
        <kbd className="rounded-md bg-primario-tecla/15 px-1.5 text-[12px] font-medium leading-5">N</kbd>
      </button>

      <nav className="-mx-1 mt-3 flex-1 overflow-y-auto px-1 baixa:mt-2" aria-label="Navegação principal">
        <Item para="/" icone={Sun} rotulo="Hoje" fim />
        <Secao titulo="Criar">
          <Item para="/estudio" icone={Clapperboard} rotulo="Estúdio" />
          <Item para="/baixar" icone={Download} rotulo="Baixar mídia" />
        </Secao>
        <Secao titulo="Acervo">
          <Item para="/lotes" icone={Layers} rotulo="Meus lotes" contador={atividade?.aguardando_revisao} alerta
            titulo={atividade?.aguardando_revisao ? `${atividade.aguardando_revisao} esperando sua revisão` : undefined} />
          <Item para="/cortes" icone={Film} rotulo="Meus cortes" contador={atividade?.n_cortes} />
          <Item para="/biblioteca" icone={Library} rotulo="Biblioteca" />
        </Secao>
        <Secao titulo="Compartilhar">
          <Item para="/publicar" icone={Send} rotulo="Publicar" />
        </Secao>
        <Secao titulo="Ajustes">
          <Item para="/aparencia" icone={Palette} rotulo="Estilo dos vídeos" />
          <Item para="/configuracoes" icone={Settings} rotulo="Configurações" />
        </Secao>
        <Extras />
      </nav>

      <div className="mt-2 shrink-0 border-t border-linha pt-2 baixa:mt-1.5 baixa:pt-1.5"><Armazenamento /></div>
      {/* tela baixa (1366×768 ou menos): Abrir pasta e Fechar numa linha só; a versão fica no menu da Ajuda, no topo
          (e continua em Configurações › Sistema), para "Configurações" caber no menu sem rolar */}
      <div className="flex shrink-0 flex-col baixa:flex-row baixa:items-center baixa:justify-between baixa:gap-1">
        <div className="flex shrink-0 items-center justify-between gap-1 text-[12px] text-texto3">
          <BotaoAbrirDados />
          {sistema && <span className="num truncate baixa:hidden" title="Versão instalada · tudo é processado no seu PC">v{sistema.versao}</span>}
          <BotaoFechar />
        </div>
      </div>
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

function ChipAtividade() {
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
        className="flex h-8 items-center gap-2.5 rounded-full border border-linha bg-painel2 pl-3 pr-3.5 text-[13px] hover:border-linha2">
        <Loader2 className="h-3.5 w-3.5 animate-spin text-primario-claro" />
        <span className="font-medium text-texto">{rotuloTrabalho(principal)}</span>
        <Barra valor={principal.progresso} className="w-20 max-[1279px]:hidden" />
        <span className="num w-8 text-right text-texto2">{pct}%</span>
        {lista.length > 1 && <span className="num whitespace-nowrap rounded-full bg-painel3 px-2 text-[12px] leading-5 text-texto2">+{lista.length - 1}<span className="max-[1279px]:hidden"> {lista.length - 1 === 1 ? 'outro' : 'outros'}</span></span>}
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

function Cabecalho({ trilha }: { trilha: Migalha[] }) {
  const { sistema } = useApp()
  return (
    <header className="relative z-30 flex h-12 shrink-0 items-center justify-between gap-4 border-b border-linha bg-barra-topo px-6 backdrop-blur xl:px-8">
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
        <ChipAtividade />
        <ChipAtualizacao />
        <AjudaTopo />
        <BotaoClaroEscuro />
        <ErrosGuardados />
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

/** 1.8.1: claro ou escuro num clique, ao lado do sino. "Igual ao Windows" continua em Configurações. */
function BotaoClaroEscuro() {
  const toast = useToast()
  const { atualizarConfig } = useApp()
  const { fundo, naTela } = useCores()
  const claro = naTela === 'claro'
  async function trocar() {
    const novo = claro ? 'escuro' : 'claro'
    const soltar = segurarCores()          // a configuração de antes, lida no meio do caminho, não desfaz a escolha
    aplicarFundo(novo)                     // a tela muda no clique
    try { await api.salvarConfig({ fundo_interface: novo }) } catch (e) { aplicarFundo(fundo); toast.erro(e) } finally { soltar(); atualizarConfig() }
  }
  return <BotaoIcone icone={claro ? Moon : Sun} rotulo={claro ? 'Mudar para o modo escuro' : 'Mudar para o modo claro'} onClick={trocar} />
}

/** "Fechar o app" de verdade (o servidor também), sem depender do ícone perto do relógio. */
function BotaoFechar() {
  const { atividade, semConexao } = useApp()
  const confirmar = useConfirmar()
  const [fechado, setFechado] = useState(false)
  if (MOCK || semConexao) return null
  if (fechado) return <span className="px-2 text-texto3">Fechado</span>
  return (
    <button type="button" className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-painel2 px-2 font-medium text-erro hover:ring-1 hover:ring-inset hover:ring-erro/50" title="Fechar o Destaq (não desliga o PC)" aria-label="Fechar o Destaq (não desliga o PC)"
      onClick={async () => {
        const ocupado = !!atividade?.trabalhos.length
        const marcados = (await apiRedes.estado().catch(() => null))?.postagens.filter((p) => NA_FILA.includes(p.estado)).length ?? 0
        if (!(await confirmar({
          titulo: 'Fechar o Destaq?',
          texto: marcados ? `${marcados === 1 ? 'Tem 1 vídeo agendado' : `Tem ${marcados} vídeos agendados`} para o Instagram, e só ${marcados === 1 ? 'sai' : 'saem'} com o Destaq aberto.` : ocupado ? 'Ainda tem coisa sendo processada. Ela para agora e continua (ou recomeça) quando você abrir o app de novo.'
            : temMudancaSemSalvar() ? 'Você tem mudanças não salvas nesta tela: elas se perdem.' : 'Para abrir de novo, use o atalho Destaq.',
          confirmar: 'Fechar o app', perigo: !!marcados || ocupado || temMudancaSemSalvar(),
        }))) return
        avisarQueFechou()
        liberarSaida()          // já confirmou: a janela fecha sem perguntar de novo
        try { await api.sair() } catch { /* já fechando */ }
        setFechado(true)
        setTimeout(() => { try { window.close() } catch { /* janela do navegador */ } }, 600)
      }}>
      <Power className="h-3.5 w-3.5" />Fechar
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
  const { pathname, hash } = useLocation()
  useEffect(() => {
    if (!hash) document.getElementById('conteudo')?.scrollTo({ top: 0 })
  }, [pathname]) // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <TrilhaCtx.Provider value={setTrilha}>
      <a href="#conteudo" onClick={(e) => { e.preventDefault(); document.getElementById('conteudo')?.focus() }}
        className="fixed left-3 top-3 z-[60] inline-flex h-10 -translate-y-[calc(100%+24px)] items-center rounded-lg bg-primario px-3 text-[14px] font-semibold text-primario-texto transition-transform focus:translate-y-0 focus:shadow-flutua">
        Pular para o conteúdo
      </a>
      <div className="flex h-full min-w-[1000px] overflow-clip">
        <BarraLateral />
        <div className="flex min-w-0 flex-1 flex-col">
          <Cabecalho trilha={trilha} />
          <FaixaAppFechado />
          <main id="conteudo" tabIndex={-1} className="relative min-h-0 flex-1 overflow-y-auto outline-none">
            <Outlet />
          </main>
          <ModalNovidades />
          <EntrarContas />
          <BoasVindas />
          <PerguntaRetomarFila />
          <TelaAtualizando />
        </div>
      </div>
    </TrilhaCtx.Provider>
  )
}
