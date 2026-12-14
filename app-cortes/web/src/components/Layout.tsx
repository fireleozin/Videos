import { createContext, useContext, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import {
  ChevronRight, Clapperboard, Download, Film, FolderOpen, HardDrive, Laugh, Layers, Loader2, Palette, Plus, Power, Send, Settings, Target,
  Unplug,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { useApp } from '../lib/contexto'
import { useAtalho, useFora } from '../lib/hooks'
import { cx, faltam, gb } from '../lib/formato'
import { MOCK, api } from '../api/client'
import { useToast } from './Toast'
import { useLiberarEspaco } from './Limpeza'
import type { Trabalho } from '../api/types'
import { Barra, useConfirmar } from './ui'
import { Notificacoes } from './Notificacoes'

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
function Item({ para, icone: Icone, rotulo, contador, alerta }:
  { para: string; icone: LucideIcon; rotulo: string; contador?: number; alerta?: boolean }) {
  return (
    <NavLink
      to={para}
      className={({ isActive }) => cx(
        'group flex h-9 items-center gap-2.5 rounded-[10px] px-2.5 text-[14px] transition-colors',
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
    <div className="mt-5">
      <div className="mb-1.5 px-2.5 text-[12px] font-semibold text-texto3">{titulo}</div>
      <div className="space-y-0.5">{children}</div>
    </div>
  )
}

const rotuloDisco = (n: string) => (/^[a-z]:\\?$/i.test(n) ? `Disco ${n[0].toUpperCase()}` : 'Disco do app')

function Armazenamento() {
  const { sistema } = useApp()
  const toast = useToast()
  const { liberar, limpando } = useLiberarEspaco()
  const discoApp = (sistema?.disco_app ?? 'D:').toUpperCase()
  const principal = sistema?.armazenamento.find((d) => d.nome.toUpperCase() === discoApp) ?? sistema?.armazenamento[0]
  const outros = sistema?.armazenamento.filter((d) => d !== principal) ?? []
  return (
    <div className="rounded-xl border border-linha bg-painel2/60 p-3">
      <div className="mb-2.5 flex items-center gap-2 text-[13px] font-medium text-texto">
        <HardDrive className="h-4 w-4 text-texto3" /> Armazenamento
      </div>
      {!sistema && <div className="space-y-2"><div className="esqueleto h-3 w-full" /><div className="esqueleto h-3 w-2/3" /></div>}
      {principal && (
        <div title="O app guarda tudo neste disco">
          <div className="mb-1 flex justify-between text-[12px]">
            <span className="font-medium text-texto">{rotuloDisco(principal.nome)}</span>
            <span className="num text-texto2">{gb(principal.livre_gb)} livres</span>
          </div>
          <Barra valor={1 - principal.livre_gb / principal.total_gb}
            cor={principal.livre_gb < 20 ? 'bg-erro' : principal.livre_gb / principal.total_gb < 0.15 ? 'bg-atencao' : 'bg-texto2/70'} className="h-1" />
        </div>
      )}
      {sistema && (
        <div className="mt-2 text-[12px] leading-4 text-texto3">
          <div className="num">Vídeos do app: {gb(sistema.ocupado_gb_dados)}</div>
          <div className="-mx-1 mt-1 flex items-center justify-between">
          <button type="button" className="rounded px-1 text-texto2 hover:bg-painel3 hover:text-texto" disabled={limpando}
            title="Apaga originais e arquivos de trabalho que não fazem mais falta" onClick={liberar}>
            {limpando ? 'Limpando…' : 'Liberar espaço'}
          </button>
          <button type="button" className="flex items-center gap-1 rounded px-1 text-texto2 hover:bg-painel3 hover:text-texto"
            title="Abre a pasta do app no Explorador de Arquivos"
            onClick={async () => {
              try {
                await api.abrirPasta('dados')
                toast.info('Pasta aberta no Explorador de Arquivos.')
              } catch (e) {
                toast.erro(e)
              }
            }}>
            <FolderOpen className="h-3 w-3" />Abrir
          </button>
          </div>
        </div>
      )}
      {outros.filter((d) => /^[a-z]:/i.test(d.nome)).map((d) => (
        <div key={d.nome} className="num mt-1 flex justify-between text-[12px] text-texto3" title="O app não grava nada neste disco">
          <span>{rotuloDisco(d.nome)} (não usado)</span><span>{gb(d.livre_gb)} livres</span>
        </div>
      ))}
    </div>
  )
}

function BarraLateral() {
  const { atividade, sistema } = useApp()
  const nav = useNavigate()
  useAtalho('n', () => nav('/estudio'))
  return (
    <aside className="flex h-full w-[248px] shrink-0 flex-col border-r border-linha bg-painel/70 px-3 pb-3 pt-4">
      <Link to="/estudio" className="flex items-center gap-2.5 px-1.5">
        {/* logo: traço inclinado de faixa sobre o asfalto (nada de quadrado amarelo com número) */}
        <span className="flex h-9 w-9 items-center justify-center overflow-hidden rounded-[10px] border border-linha2 bg-painel3">
          <svg viewBox="0 0 32 32" className="h-9 w-9" aria-hidden>
            <path d="M9 34 L13 -2" stroke="rgb(var(--texto3) / .35)" strokeWidth="1.5" />
            <path d="M23 34 L27 -2" stroke="rgb(var(--texto3) / .35)" strokeWidth="1.5" />
            <path d="M14.5 27 L16.4 18.5 M17.4 14 L19.3 5.5" stroke="rgb(var(--marca))" strokeWidth="3.6" strokeLinecap="round" />
          </svg>
        </span>
        <span className="leading-tight">
          <span className="block text-[15px] font-semibold tracking-[-0.01em]">Estúdio de Cortes</span>
          <span className="block text-[12px] text-texto3">Editor local do canal</span>
        </span>
      </Link>

      <button
        onClick={() => nav('/estudio')}
        className="mt-5 flex h-11 items-center gap-2 rounded-xl bg-primario px-3.5 text-[15px] font-semibold text-primario-texto shadow-[inset_0_1px_0_#ffffff33] transition-[background-color,transform] duration-150 hover:bg-primario-hover active:scale-[.97] active:bg-primario-pressionado"
      >
        <Plus className="h-[18px] w-[18px]" strokeWidth={2.4} />
        <span className="flex-1 text-left">Novo</span>
        <kbd className="rounded-md bg-white/15 px-1.5 text-[12px] font-medium leading-5">N</kbd>
      </button>

      <nav className="-mx-1 mt-1 flex-1 overflow-y-auto px-1" aria-label="Navegação principal">
        <Secao titulo="Criar">
          <Item para="/estudio" icone={Clapperboard} rotulo="Estúdio" />
          <Item para="/baixar" icone={Download} rotulo="Baixar mídia" />
        </Secao>
        <Secao titulo="Acervo">
          <Item para="/lotes" icone={Layers} rotulo="Lotes / revisão" contador={atividade?.aguardando_revisao} alerta />
          <Item para="/cortes" icone={Film} rotulo="Meus cortes" contador={atividade?.n_cortes} />
          <Item para="/memes" icone={Laugh} rotulo="Memes" />
        </Secao>
        <Secao titulo="Compartilhar">
          <Item para="/publicar" icone={Send} rotulo="Publicar" />
        </Secao>
        <div className="mx-2.5 my-4 h-px bg-linha" />
        <div className="space-y-0.5">
          <Item para="/referencias" icone={Target} rotulo="Referências" />
          <Item para="/aparencia" icone={Palette} rotulo="Aparência" />
          <Item para="/configuracoes" icone={Settings} rotulo="Configurações" />
        </div>
      </nav>

      <Armazenamento />
      <div className="mt-2.5 flex items-center justify-between gap-2 px-1 text-[12px] text-texto3">
        <span>{sistema ? `v${sistema.versao} · ` : ''}Tudo processado no seu PC</span>
        <BotaoFechar />
      </div>
    </aside>
  )
}

// ------------------------------------------------------------------ cabeçalho
const NOME_TRABALHO: Record<Trabalho['tipo'], string> = {
  analise: 'Analisando', renderizacao: 'Gerando vídeos', previa: 'Gerando prévia', download: 'Baixando', referencia: 'Estudando referência',
}

function rotuloTrabalho(t: Trabalho) {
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
        className="flex h-9 items-center gap-2.5 rounded-full border border-linha bg-painel2 pl-3 pr-3.5 text-[13px] hover:border-linha2">
        <Loader2 className="h-3.5 w-3.5 animate-spin text-primario-claro" />
        <span className="font-medium text-texto">{rotuloTrabalho(principal)}</span>
        <Barra valor={principal.progresso} className="w-20" />
        <span className="num w-8 text-right text-texto2">{pct}%</span>
        {lista.length > 1 && <span className="num whitespace-nowrap rounded-full bg-painel3 px-2 text-[12px] leading-5 text-texto2">+{lista.length - 1} {lista.length - 1 === 1 ? 'outro' : 'outros'}</span>}
      </button>
      {aberto && (
        <div className="absolute right-0 top-11 z-40 w-[360px] animate-entra rounded-xl border border-linha2 bg-painel p-2 shadow-flutua">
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
                    <span className="truncate">{t.mensagem}</span>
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
  const { semConexao, sistema } = useApp()
  return (
    <header className="relative z-30 flex h-14 shrink-0 items-center justify-between gap-4 border-b border-linha bg-fundo/80 px-8 backdrop-blur">
      <nav aria-label="Trilha" className="flex min-w-0 items-center gap-1.5 text-[13px]">
        {trilha.map((m, i) => (
          <span key={i} className="flex min-w-0 items-center gap-1.5">
            {i > 0 && <ChevronRight className="h-3.5 w-3.5 shrink-0 text-texto3" />}
            {m.para && i < trilha.length - 1
              ? <Link to={m.para} className="truncate text-texto2 hover:text-texto">{m.rotulo}</Link>
              : <span className={cx('truncate', i === trilha.length - 1 ? 'font-medium text-texto' : 'text-texto2')}>{m.rotulo}</span>}
          </span>
        ))}
      </nav>
      <div className="flex shrink-0 items-center gap-2.5">
        {MOCK && <span className="rounded-full border border-atencao/30 bg-atencao/10 px-2.5 py-1 text-[12px] font-medium text-atencao">Dados de exemplo</span>}
        {sistema?.simulacao && <span className="rounded-full border border-atencao/30 bg-atencao/10 px-2.5 py-1 text-[12px] font-medium text-atencao" title="O motor está em modo de simulação: nenhum vídeo é gerado de verdade.">Simulação</span>}
        {semConexao && (
          <span className="flex items-center gap-1.5 rounded-full border border-erro/30 bg-erro/10 px-2.5 py-1 text-[12px] font-medium text-erro">
            <Unplug className="h-3.5 w-3.5" /> Motor desligado
          </span>
        )}
        <ChipAtividade />
        <Notificacoes />
      </div>
    </header>
  )
}

/** "Fechar o app" de verdade (o servidor também), sem depender do ícone perto do relógio. */
function BotaoFechar() {
  const { atividade } = useApp()
  const confirmar = useConfirmar()
  const [fechado, setFechado] = useState(false)
  if (MOCK) return null
  if (fechado) return <span className="text-texto3">Fechado</span>
  return (
    <button type="button" className="inline-flex items-center gap-1 rounded px-1 text-texto3 hover:text-erro" title="Fecha o Estúdio de Cortes"
      onClick={async () => {
        const ocupado = !!atividade?.trabalhos.length
        if (!(await confirmar({
          titulo: 'Fechar o Estúdio de Cortes?',
          texto: ocupado ? 'Ainda tem coisa sendo processada. Ela para agora e continua (ou recomeça) quando você abrir o app de novo.' : 'Para abrir de novo, use o atalho Estúdio de Cortes.',
          confirmar: 'Fechar o app', perigo: ocupado,
        }))) return
        try { await api.sair() } catch { /* já fechando */ }
        setFechado(true)
        setTimeout(() => { try { window.close() } catch { /* janela do navegador */ } }, 600)
      }}>
      <Power className="h-3.5 w-3.5" />Fechar
    </button>
  )
}

// ------------------------------------------------------------------ sinal da janela + aviso de atualização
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

function AvisoAtualizacao() {
  const toast = useToast()
  const [nova, setNova] = useState<string | null>(null)
  useEffect(() => {
    let vivo = true
    api.atualizacao().then((a) => {
      if (!vivo) return
      let dispensada = ''
      try { dispensada = localStorage.getItem('atualizacao-dispensada') ?? '' } catch { /* sem armazenamento */ }
      if (a.ha_nova && a.disponivel && a.disponivel !== dispensada) setNova(a.disponivel)
      const u = a.ultima
      if (u && Date.now() / 1000 - u.quando < 3600) {      // acabou de atualizar: avisa uma vez
        const chave = `aviso-atualizacao-${u.quando}`
        let visto = false
        try { visto = !!localStorage.getItem(chave); localStorage.setItem(chave, '1') } catch { /* sem armazenamento */ }
        if (!visto) {
          if (u.ok) toast.ok(`Estúdio atualizado para a versão ${u.para}.`)
          else toast.erro(`A atualização não deu certo: ${u.erro}`)
        }
      }
    }).catch(() => {})
    return () => { vivo = false }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps
  if (!nova) return null
  return (
    <div className="flex items-center justify-center gap-2 border-b border-primario-borda/30 bg-primario-fundo px-4 py-2 text-[13px] text-texto">
      <Download className="h-4 w-4 text-primario-claro" />
      Versão {nova} disponível.
      <Link to="/configuracoes#atualizacoes" className="font-medium text-primario-claro underline-offset-2 hover:underline">Ver o que mudou e atualizar</Link>
      <button type="button" className="ml-3 rounded-md border border-linha2 bg-painel2 px-2.5 py-0.5 text-[12px] font-medium text-texto2 transition-colors hover:border-texto3 hover:bg-painel3 hover:text-texto"
        onClick={() => { try { localStorage.setItem('atualizacao-dispensada', nova) } catch { /* sem armazenamento */ } setNova(null) }}>
        Lembrar depois
      </button>
    </div>
  )
}

export function Layout() {
  const [trilha, setTrilha] = useState<Migalha[]>([])
  useSinalDaJanela()
  return (
    <TrilhaCtx.Provider value={setTrilha}>
      <div className="flex h-full min-w-[1000px]">
        <BarraLateral />
        <div className="flex min-w-0 flex-1 flex-col">
          <Cabecalho trilha={trilha} />
          <AvisoAtualizacao />
          <main id="conteudo" className="relative min-h-0 flex-1 overflow-y-auto">
            <Outlet />
          </main>
        </div>
      </div>
    </TrilhaCtx.Provider>
  )
}
